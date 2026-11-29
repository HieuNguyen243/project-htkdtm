"""Supabase Data Mart provider with transparent local fallback for TV2 BI views."""

from __future__ import annotations

import csv
import json
import os
import urllib.request
from pathlib import Path
from typing import Any

from config import (
    DEFAULT_REAL_LISTINGS_PATH,
    DEFAULT_SUPABASE_ANON_KEY,
    DEFAULT_SUPABASE_URL,
    DISTRICTS,
    ROOM_TYPES,
)
from providers.base import load_listings_csv


class SupabaseProvider:
    """Connects to TV2 Supabase Data Mart views or safely falls back to local listings.csv."""

    def __init__(
        self,
        supabase_url: str | None = None,
        supabase_anon_key: str | None = None,
        local_csv_path: Path = DEFAULT_REAL_LISTINGS_PATH,
    ) -> None:
        self.supabase_url = (supabase_url or DEFAULT_SUPABASE_URL or "").rstrip("/")
        self.supabase_anon_key = supabase_anon_key or DEFAULT_SUPABASE_ANON_KEY or ""
        self.local_csv_path = Path(local_csv_path)
        self._cached_listings: dict[str, dict[str, Any]] | None = None
        self._is_connected_to_supabase = False

    def is_supabase_configured(self) -> bool:
        """Check if both Supabase URL and anon key are provided."""
        return bool(self.supabase_url and self.supabase_anon_key)

    def _fetch_supabase_table(self, table_name: str, limit: int = 1000) -> list[dict[str, Any]] | None:
        """Fetch rows from Supabase PostgREST endpoint."""
        if not self.is_supabase_configured():
            return None

        endpoint = f"{self.supabase_url}/rest/v1/{table_name}?select=*&limit={limit}"
        headers = {
            "apikey": self.supabase_anon_key,
            "Authorization": f"Bearer {self.supabase_anon_key}",
            "Content-Type": "application/json",
            "User-Agent": "Streamlit-TV4-SupabaseClient",
        }

        try:
            req = urllib.request.Request(endpoint, headers=headers)
            with urllib.request.urlopen(req, timeout=3.0) as response:
                if response.status == 200:
                    data = json.loads(response.read().decode("utf-8"))
                    self._is_connected_to_supabase = True
                    return data
        except Exception:
            pass

        return None

    def get_listings_dict(self) -> dict[str, dict[str, Any]]:
        """Return dict of listings keyed by listing_id (Supabase mart_listings or local fallback)."""
        if self._cached_listings is not None:
            return self._cached_listings

        # 1. Try Supabase mart_listings
        sb_rows = self._fetch_supabase_table("mart_listings")
        if sb_rows and isinstance(sb_rows, list) and len(sb_rows) > 0:
            listings: dict[str, dict[str, Any]] = {}
            for row in sb_rows:
                lid = str(row.get("listing_id") or "").strip()
                if lid:
                    listings[lid] = row
            self._cached_listings = listings
            return self._cached_listings

        # 2. Local fallback to clean TV1 listings.csv
        try:
            self._cached_listings = load_listings_csv(self.local_csv_path)
        except Exception:
            self._cached_listings = {}

        return self._cached_listings

    def get_listings_list(self) -> list[dict[str, Any]]:
        """Return list of listings dicts."""
        return list(self.get_listings_dict().values())

    def get_status_summary(self) -> dict[str, Any]:
        """Return current provider connection metadata."""
        listings = self.get_listings_dict()
        return {
            "source": "Supabase Data Mart (TV2)" if self._is_connected_to_supabase else "Local Clean Dataset TV1 (listings.csv)",
            "is_supabase": self._is_connected_to_supabase,
            "total_listings": len(listings),
            "supabase_url": self.supabase_url or "Chưa cấu hình",
            "fallback_path": str(self.local_csv_path),
        }

    def get_market_summary(self) -> list[dict[str, Any]]:
        """Fetch or compute mart_market_summary (grouped by district and room_type)."""
        sb_data = self._fetch_supabase_table("mart_market_summary")
        if sb_data:
            return sb_data

        # Fallback computation on 650 room-basis listings
        listings = self.get_listings_list()
        groups: dict[tuple[str, str], list[float]] = {}
        areas: dict[tuple[str, str], list[float]] = {}

        for item in listings:
            if item.get("price_basis") != "room":
                continue
            dist = item.get("district") or "Chưa rõ"
            rtype = item.get("room_type") or "Chưa rõ"
            rent = item.get("rent_vnd_month")
            area = item.get("area_m2")
            if rent is not None and float(rent) > 0:
                groups.setdefault((dist, rtype), []).append(float(rent))
                if area is not None and float(area) > 0:
                    areas.setdefault((dist, rtype), []).append(float(rent) / float(area))

        result: list[dict[str, Any]] = []
        for (dist, rtype), rents in sorted(groups.items()):
            rents_sorted = sorted(rents)
            n = len(rents_sorted)
            med_rent = rents_sorted[n // 2] if n % 2 != 0 else (rents_sorted[n // 2 - 1] + rents_sorted[n // 2]) / 2
            avg_rent = sum(rents) / n
            unit_prices = sorted(areas.get((dist, rtype), []))
            med_unit = 0.0
            if unit_prices:
                nu = len(unit_prices)
                med_unit = unit_prices[nu // 2] if nu % 2 != 0 else (unit_prices[nu // 2 - 1] + unit_prices[nu // 2]) / 2

            result.append({
                "district": dist,
                "room_type": rtype,
                "room_type_label": ROOM_TYPES.get(rtype, rtype),
                "listing_count": n,
                "median_rent": med_rent,
                "avg_rent": avg_rent,
                "min_rent": rents_sorted[0],
                "max_rent": rents_sorted[-1],
                "median_rent_per_m2": med_unit,
            })
        return result

    @staticmethod
    def _median(values: list[float]) -> float:
        if not values:
            return 0.0
        sorted_vals = sorted(values)
        n = len(sorted_vals)
        return sorted_vals[n // 2] if n % 2 != 0 else (sorted_vals[n // 2 - 1] + sorted_vals[n // 2]) / 2

    def get_district_summary(self) -> list[dict[str, Any]]:
        """Compute true per-district medians on room-basis listings (avoiding average-of-medians bias)."""
        listings = self.get_listings_list()
        by_dist: dict[str, list[float]] = {}
        unit_by_dist: dict[str, list[float]] = {}

        for item in listings:
            if item.get("price_basis") != "room":
                continue
            dist = item.get("district") or "Chưa rõ"
            rent = item.get("rent_vnd_month")
            area = item.get("area_m2")
            if rent is not None and float(rent) > 0:
                by_dist.setdefault(dist, []).append(float(rent))
                if area is not None and float(area) > 0:
                    unit_by_dist.setdefault(dist, []).append(float(rent) / float(area))

        summary: list[dict[str, Any]] = []
        for dist, rents in sorted(by_dist.items(), key=lambda kv: self._median(kv[1]), reverse=True):
            summary.append({
                "district": dist,
                "listing_count": len(rents),
                "median_rent": self._median(rents),
                "avg_rent": sum(rents) / len(rents),
                "median_rent_per_m2": self._median(unit_by_dist.get(dist, [])),
            })
        return summary

    def get_affordability_stats(self) -> dict[str, Any]:
        """Fetch or compute mart_affordability (budget coverage for 2M, 3M, 4M, 5M)."""
        sb_data = self._fetch_supabase_table("mart_affordability")
        if sb_data and isinstance(sb_data, list) and len(sb_data) > 0:
            return sb_data[0] if isinstance(sb_data[0], dict) else {}

        # Fallback computation on room-basis listings
        listings = [l for l in self.get_listings_list() if l.get("price_basis") == "room"]
        total = len(listings) or 1
        rents = [float(l["rent_vnd_month"]) for l in listings if l.get("rent_vnd_month")]

        under_2m = sum(1 for r in rents if r <= 2_000_000)
        under_3m = sum(1 for r in rents if r <= 3_000_000)
        under_4m = sum(1 for r in rents if r <= 4_000_000)
        under_5m = sum(1 for r in rents if r <= 5_000_000)

        # Deposit stats
        has_deposit = [l for l in listings if l.get("deposit_vnd") is not None or l.get("deposit_months") is not None]

        return {
            "total_room_listings": total,
            "under_2m_count": under_2m,
            "under_2m_pct": round(under_2m / total * 100, 1),
            "under_3m_count": under_3m,
            "under_3m_pct": round(under_3m / total * 100, 1),
            "under_4m_count": under_4m,
            "under_4m_pct": round(under_4m / total * 100, 1),
            "under_5m_count": under_5m,
            "under_5m_pct": round(under_5m / total * 100, 1),
            "listings_with_deposit_count": len(has_deposit),
            "listings_with_deposit_pct": round(len(has_deposit) / total * 100, 1),
        }

    def get_data_quality_stats(self) -> dict[str, Any]:
        """Fetch or compute mart_data_quality."""
        sb_data = self._fetch_supabase_table("mart_data_quality")
        if sb_data and isinstance(sb_data, list) and len(sb_data) > 0:
            return sb_data[0] if isinstance(sb_data[0], dict) else {}

        listings = self.get_listings_list()
        total = len(listings) or 1

        missing_posted = sum(1 for l in listings if not l.get("posted_date"))
        missing_area = sum(
            1 for l in listings
            if l.get("area_m2") is None or float(l.get("area_m2") or 0) <= 0
        )
        missing_deposit = sum(1 for l in listings if l.get("deposit_vnd") is None and l.get("deposit_months") is None)
        area_only_coords = sum(1 for l in listings if l.get("geo_confidence") in ("area_only", "unknown"))

        # Missing fees: no fee item has known/free/included status
        missing_fees = 0
        possible_dups = 0
        for l in listings:
            fees = l.get("fees") or l.get("fees_json") or {}
            if isinstance(fees, str):
                try:
                    fees = json.loads(fees)
                except Exception:
                    fees = {}
            has_fee = isinstance(fees, dict) and any(
                isinstance(v, dict) and v.get("status") in ("known", "free", "included")
                for v in fees.values()
            )
            if not has_fee:
                missing_fees += 1

            flags = l.get("quality_flags") or []
            if isinstance(flags, str):
                try:
                    flags = json.loads(flags)
                except Exception:
                    flags = []
            if "POSSIBLE_DUPLICATE" in flags:
                possible_dups += 1

        return {
            "total_records": total,
            "missing_posted_count": missing_posted,
            "missing_posted_pct": round(missing_posted / total * 100, 1),
            "missing_area_count": missing_area,
            "missing_area_pct": round(missing_area / total * 100, 1),
            "missing_deposit_count": missing_deposit,
            "missing_deposit_pct": round(missing_deposit / total * 100, 1),
            "missing_fees_count": missing_fees,
            "missing_fees_pct": round(missing_fees / total * 100, 1),
            "area_only_geo_count": area_only_coords,
            "area_only_geo_pct": round(area_only_coords / total * 100, 1),
            "possible_duplicate_count": possible_dups,
            "possible_duplicate_pct": round(possible_dups / total * 100, 1),
        }
