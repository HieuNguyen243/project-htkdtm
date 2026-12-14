"""Supabase Data Mart provider (REST API + optional PostgreSQL Reader)."""

from __future__ import annotations

import json
import os
import sys
import urllib.parse
import urllib.request
from decimal import Decimal
from pathlib import Path
from typing import Any

from config import (
    DEFAULT_REAL_LISTINGS_PATH,
    DEFAULT_SUPABASE_ANON_KEY,
    DEFAULT_SUPABASE_URL,
    PRICE_BASIS_LABELS,
    ROOM_TYPES,
)
from providers.base import load_listings_csv

FRONTEND_DIR = Path(__file__).resolve().parents[1]
BI_BACKEND_DIR = FRONTEND_DIR.parent / "backend" / "bi"


def _read_dotenv_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    try:
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key:
                values[key] = val
    except Exception:
        return {}
    return values


def _parse_json_value(value: Any, fallback: Any) -> Any:
    if isinstance(value, type(fallback)):
        return value
    if isinstance(value, str) and value.strip():
        try:
            parsed = json.loads(value)
            if isinstance(parsed, type(fallback)):
                return parsed
        except Exception:
            return fallback
    return fallback


def _to_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, Decimal):
        return float(value)
    try:
        return float(value)
    except (ValueError, TypeError):
        return None


def _to_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(float(value))
    except (ValueError, TypeError):
        return None


class SupabaseProvider:
    """Connects to TV2 Supabase Data Mart views (REST or PG Reader)."""

    def __init__(
        self,
        supabase_url: str | None = None,
        supabase_anon_key: str | None = None,
        local_csv_path: Path = DEFAULT_REAL_LISTINGS_PATH,
    ) -> None:
        explicit_empty = (supabase_url == "" and supabase_anon_key == "")
        bi_api_env = {} if explicit_empty else _read_dotenv_file(BI_BACKEND_DIR / ".env.api")
        bi_reader_env = {} if explicit_empty else _read_dotenv_file(BI_BACKEND_DIR / ".env.reader")

        if supabase_url is not None:
            resolved_url = supabase_url
        else:
            resolved_url = os.environ.get("SUPABASE_URL") or DEFAULT_SUPABASE_URL or bi_api_env.get("SUPABASE_URL", "")

        if supabase_anon_key is not None:
            resolved_key = supabase_anon_key
        else:
            resolved_key = os.environ.get("SUPABASE_ANON_KEY") or DEFAULT_SUPABASE_ANON_KEY or bi_api_env.get("SUPABASE_ANON_KEY", "")

        self.supabase_url = (resolved_url or "").rstrip("/")
        self.supabase_anon_key = resolved_key or ""
        self.local_csv_path = Path(local_csv_path)
        self._allow_pg_reader = not explicit_empty and bool(
            os.environ.get("BI_DB_PASSWORD") or bi_reader_env.get("BI_DB_PASSWORD")
        )
        self._cached_listings: dict[str, dict[str, Any]] | None = None
        self._is_connected_to_supabase = False
        self._connection_mode = "local_csv"

    def is_supabase_configured(self) -> bool:
        """Check if Supabase REST credentials or PostgreSQL Reader credentials are configured."""
        return bool((self.supabase_url and self.supabase_anon_key) or self._allow_pg_reader)

    def _fetch_via_rest(self, table_name: str, page_size: int = 1000) -> list[dict[str, Any]] | None:
        if not (self.supabase_url and self.supabase_anon_key):
            return None

        headers = {
            "apikey": self.supabase_anon_key,
            "Authorization": f"Bearer {self.supabase_anon_key}",
            "Accept": "application/json",
            "User-Agent": "Streamlit-TV4-SupabaseClient",
        }
        all_rows: list[dict[str, Any]] = []
        offset = 0

        try:
            while True:
                query = urllib.parse.urlencode({"select": "*", "limit": page_size, "offset": offset})
                endpoint = f"{self.supabase_url}/rest/v1/{table_name}?{query}"
                req = urllib.request.Request(endpoint, headers=headers)
                with urllib.request.urlopen(req, timeout=5.0) as response:
                    if response.status != 200:
                        return None
                    batch = json.loads(response.read().decode("utf-8"))
                    if not isinstance(batch, list):
                        return None
                    all_rows.extend(batch)
                    if len(batch) < page_size:
                        break
                    offset += page_size
            self._is_connected_to_supabase = True
            self._connection_mode = "supabase_rest"
            return all_rows
        except Exception:
            return None

    def _fetch_via_pg_reader(self, table_name: str) -> list[dict[str, Any]] | None:
        if not self._allow_pg_reader:
            return None
        try:
            if str(BI_BACKEND_DIR) not in sys.path:
                sys.path.insert(0, str(BI_BACKEND_DIR))
            from cloud_database import fetch_mart  # type: ignore[import-not-found]

            rows = fetch_mart(table_name)
            if isinstance(rows, list):
                self._is_connected_to_supabase = True
                self._connection_mode = "supabase_pg"
                return rows
        except Exception:
            return None
        return None

    def _fetch_supabase_table(self, table_name: str, limit: int = 1000) -> list[dict[str, Any]] | None:
        """Fetch rows from Supabase REST API or optional cloud_database.py PG Reader."""
        rest_rows = self._fetch_via_rest(table_name, page_size=limit)
        if rest_rows is not None:
            return rest_rows
        return self._fetch_via_pg_reader(table_name)

    @staticmethod
    def _normalize_listing_row(row: dict[str, Any]) -> dict[str, Any]:
        """Normalize mart_listings (Supabase JSONB or CSV) into unified TV4/TV3 dict format."""
        normalized = dict(row)
        fees = _parse_json_value(row.get("fees") if row.get("fees") is not None else row.get("fees_json"), {})
        amenities = _parse_json_value(row.get("amenities") if row.get("amenities") is not None else row.get("amenities_json"), {})
        flags = _parse_json_value(row.get("quality_flags") if row.get("quality_flags") is not None else row.get("quality_flags_json"), [])

        normalized["fees"] = fees
        normalized["fees_json"] = fees
        normalized["amenities"] = amenities
        normalized["amenities_json"] = amenities
        normalized["quality_flags"] = flags
        normalized["quality_flags_json"] = flags

        for num_col in ("area_m2", "rent_vnd_month", "deposit_vnd", "deposit_months", "latitude", "longitude", "rent_per_m2"):
            normalized[num_col] = _to_float(row.get(num_col))

        for int_col in ("max_occupants", "available_rooms", "known_fee_count", "known_amenity_count", "missing_amenities_info"):
            if int_col in row or row.get(int_col) is not None:
                normalized[int_col] = _to_int(row.get(int_col))

        for str_col in ("listing_id", "source_name", "source_url", "title", "description_clean", "room_type", "price_basis", "district", "ward", "address_clean", "posted_date", "collected_at", "duplicate_status"):
            val = row.get(str_col)
            normalized[str_col] = "" if val is None else str(val).strip()

        normalized["geo_confidence"] = (row.get("geo_confidence") or "unknown").strip() if isinstance(row.get("geo_confidence"), str) else (row.get("geo_confidence") or "unknown")
        return normalized

    def get_listings_dict(self) -> dict[str, dict[str, Any]]:
        """Return dict of listings keyed by listing_id (Supabase only)."""
        if self._cached_listings is not None:
            return self._cached_listings

        sb_rows = self._fetch_supabase_table("mart_listings")
        if sb_rows and isinstance(sb_rows, list) and len(sb_rows) > 0:
            listings: dict[str, dict[str, Any]] = {}
            for row in sb_rows:
                norm = self._normalize_listing_row(row)
                lid = norm["listing_id"]
                if lid:
                    listings[lid] = norm
            self._cached_listings = listings
            return self._cached_listings

        self._cached_listings = {}
        return self._cached_listings

    def get_available_batches(self) -> list[dict[str, Any]]:
        """List published real batches from Supabase, newest first."""
        rows = self._fetch_supabase_table("vw_available_batches")
        if rows is None:
            return []
        return sorted(
            rows,
            key=lambda row: (row.get("batch_no") is None, row.get("batch_no") or 0),
            reverse=True,
        )

    def get_listings_for_batch(self, batch_id: str) -> list[dict[str, Any]]:
        """Load clean representative listings for exactly one published batch."""
        if not isinstance(batch_id, str) or not batch_id.strip():
            raise ValueError("batch_id is required")
        try:
            if str(BI_BACKEND_DIR) not in sys.path:
                sys.path.insert(0, str(BI_BACKEND_DIR))
            from cloud_database import fetch_batch_listings  # type: ignore[import-not-found]
            rows = fetch_batch_listings(batch_id)
            if isinstance(rows, list):
                return [self._normalize_listing_row(row) for row in rows]
        except Exception:
            return []

        if not (self.supabase_url and self.supabase_anon_key):
            return []
        query = urllib.parse.urlencode({
            "select": "*",
            "batch_id": f"eq.{batch_id}",
        })
        try:
            req = urllib.request.Request(
                f"{self.supabase_url}/rest/v1/vw_listing_by_batch?{query}",
                headers={
                    "apikey": self.supabase_anon_key,
                    "Authorization": f"Bearer {self.supabase_anon_key}",
                    "Accept": "application/json",
                },
            )
            with urllib.request.urlopen(req, timeout=5.0) as response:
                rows = json.loads(response.read().decode("utf-8"))
            if isinstance(rows, list):
                return [self._normalize_listing_row(row) for row in rows]
        except Exception:
            return []
        return []

    def get_listings_list(self) -> list[dict[str, Any]]:
        """Return list of listings dicts."""
        return list(self.get_listings_dict().values())

    def get_status_summary(self) -> dict[str, Any]:
        """Return current provider connection metadata."""
        listings = self.get_listings_dict()
        source_labels = {
            "supabase_rest": "Supabase Data Mart REST API (TV2)",
            "supabase_pg": "Supabase PostgreSQL Reader (TV2)",
            "local_csv": "Chưa kết nối cơ sở dữ liệu",
        }
        return {
            "source": source_labels.get(self._connection_mode, source_labels["local_csv"]),
            "connection_mode": self._connection_mode,
            "is_supabase": self._is_connected_to_supabase,
            "total_listings": len(listings),
            "supabase_url": self.supabase_url or "Chưa cấu hình",
            "fallback_path": str(self.local_csv_path),
        }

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

    def get_market_summary(self, price_basis: str | None = "room") -> list[dict[str, Any]]:
        """Fetch mart_market_summary (and enrich Vietnamese labels) or compute fallback from listings."""
        sb_data = self._fetch_supabase_table("mart_market_summary")
        if sb_data:
            enriched: list[dict[str, Any]] = []
            for row in sb_data:
                basis = row.get("price_basis") or "room"
                if price_basis and price_basis != "all" and basis != price_basis:
                    continue
                rtype = row.get("room_type") or "Chưa rõ"
                enriched.append({
                    "district": row.get("district") or "Chưa rõ",
                    "room_type": rtype,
                    "room_type_label": row.get("room_type_label") or ROOM_TYPES.get(rtype, rtype),
                    "price_basis": basis,
                    "price_basis_label": PRICE_BASIS_LABELS.get(basis, basis),
                    "listing_count": _to_int(row.get("listing_count")) or 0,
                    "valid_price_count": _to_int(row.get("valid_price_count")) or 0,
                    "median_rent": _to_float(row.get("median_rent")),
                    "avg_rent": _to_float(row.get("avg_rent")),
                    "min_rent": _to_float(row.get("min_rent")),
                    "max_rent": _to_float(row.get("max_rent")),
                    "p25_rent": _to_float(row.get("p25_rent")),
                    "p75_rent": _to_float(row.get("p75_rent")),
                    "median_rent_per_m2": _to_float(row.get("median_rent_per_m2")),
                })
            enriched.sort(key=lambda r: (r["district"], r["room_type"]))
            return enriched

        listings = self.get_listings_list()
        groups: dict[tuple[str, str, str], list[float]] = {}
        areas: dict[tuple[str, str, str], list[float]] = {}

        for item in listings:
            basis = item.get("price_basis") or "unknown"
            if price_basis and price_basis != "all" and basis != price_basis:
                continue
            dist = item.get("district") or "Chưa rõ"
            rtype = item.get("room_type") or "Chưa rõ"
            rent = item.get("rent_vnd_month")
            area = item.get("area_m2")
            if rent is not None and float(rent) > 0:
                groups.setdefault((dist, rtype, basis), []).append(float(rent))
                if basis == "room" and area is not None and float(area) > 0:
                    areas.setdefault((dist, rtype, basis), []).append(float(rent) / float(area))

        result: list[dict[str, Any]] = []
        for (dist, rtype, basis), rents in sorted(groups.items()):
            rents_sorted = sorted(rents)
            n = len(rents_sorted)
            med_rent = self._median(rents_sorted)
            avg_rent = sum(rents) / n
            unit_prices = areas.get((dist, rtype, basis), [])
            med_unit = self._median(unit_prices) if unit_prices else None

            result.append({
                "district": dist,
                "room_type": rtype,
                "room_type_label": ROOM_TYPES.get(rtype, rtype),
                "price_basis": basis,
                "price_basis_label": PRICE_BASIS_LABELS.get(basis, basis),
                "listing_count": n,
                "valid_price_count": n,
                "median_rent": med_rent,
                "avg_rent": avg_rent,
                "min_rent": rents_sorted[0],
                "max_rent": rents_sorted[-1],
                "median_rent_per_m2": med_unit,
            })
        return result

    def get_affordability_stats(self) -> dict[str, Any]:
        """Fetch mart_affordability (2M, 3M, 4M, 5M budget coverage) or compute fallback."""
        sb_data = self._fetch_supabase_table("mart_affordability")
        if sb_data and isinstance(sb_data, list) and len(sb_data) > 0 and isinstance(sb_data[0], dict):
            row = sb_data[0]
            return {
                "total_room_listings": _to_int(row.get("total_room_listings")) or 0,
                "valid_price_count": _to_int(row.get("valid_price_count")) or 0,
                "under_2m_count": _to_int(row.get("under_2m_count")) or 0,
                "under_2m_pct": _to_float(row.get("under_2m_pct")) or 0.0,
                "under_3m_count": _to_int(row.get("under_3m_count")) or 0,
                "under_3m_pct": _to_float(row.get("under_3m_pct")) or 0.0,
                "under_4m_count": _to_int(row.get("under_4m_count")) or 0,
                "under_4m_pct": _to_float(row.get("under_4m_pct")) or 0.0,
                "under_5m_count": _to_int(row.get("under_5m_count")) or 0,
                "under_5m_pct": _to_float(row.get("under_5m_pct")) or 0.0,
                "listings_with_deposit_count": _to_int(row.get("listings_with_deposit_count")) or 0,
                "listings_with_deposit_pct": _to_float(row.get("listings_with_deposit_pct")) or 0.0,
            }

        listings = [l for l in self.get_listings_list() if l.get("price_basis") == "room"]
        total = len(listings) or 1
        rents = [float(l["rent_vnd_month"]) for l in listings if l.get("rent_vnd_month")]

        under_2m = sum(1 for r in rents if r <= 2_000_000)
        under_3m = sum(1 for r in rents if r <= 3_000_000)
        under_4m = sum(1 for r in rents if r <= 4_000_000)
        under_5m = sum(1 for r in rents if r <= 5_000_000)
        has_deposit = [l for l in listings if l.get("deposit_vnd") is not None or l.get("deposit_months") is not None]

        return {
            "total_room_listings": len(listings),
            "valid_price_count": len(rents),
            "under_2m_count": under_2m,
            "under_2m_pct": round(under_2m / total * 100, 2),
            "under_3m_count": under_3m,
            "under_3m_pct": round(under_3m / total * 100, 2),
            "under_4m_count": under_4m,
            "under_4m_pct": round(under_4m / total * 100, 2),
            "under_5m_count": under_5m,
            "under_5m_pct": round(under_5m / total * 100, 2),
            "listings_with_deposit_count": len(has_deposit),
            "listings_with_deposit_pct": round(len(has_deposit) / total * 100, 2),
        }

    def get_affordability_by_district(self, price_basis: str | None = "room") -> list[dict[str, Any]]:
        """Fetch mart_affordability_by_district or compute fallback matching TV2 SQL rules."""
        sb_data = self._fetch_supabase_table("mart_affordability_by_district")
        if sb_data and isinstance(sb_data, list):
            rows: list[dict[str, Any]] = []
            for row in sb_data:
                basis = row.get("price_basis") or "room"
                if price_basis and price_basis != "all" and basis != price_basis:
                    continue
                rows.append({
                    "district": row.get("district") or "Chưa rõ",
                    "price_basis": basis,
                    "total_listings": _to_int(row.get("total_listings")) or 0,
                    "valid_price_count": _to_int(row.get("valid_price_count")) or 0,
                    "under_2m_count": _to_int(row.get("under_2m_count")) or 0,
                    "under_2m_pct": _to_float(row.get("under_2m_pct")) or 0.0,
                    "under_3m_count": _to_int(row.get("under_3m_count")) or 0,
                    "under_3m_pct": _to_float(row.get("under_3m_pct")) or 0.0,
                    "under_4m_count": _to_int(row.get("under_4m_count")) or 0,
                    "under_4m_pct": _to_float(row.get("under_4m_pct")) or 0.0,
                    "under_5m_count": _to_int(row.get("under_5m_count")) or 0,
                    "under_5m_pct": _to_float(row.get("under_5m_pct")) or 0.0,
                    "listings_with_deposit_count": _to_int(row.get("listings_with_deposit_count")) or 0,
                    "listings_with_deposit_pct": _to_float(row.get("listings_with_deposit_pct")) or 0.0,
                })
            return sorted(rows, key=lambda r: r["under_3m_pct"], reverse=True)

        groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
        for item in self.get_listings_list():
            basis = item.get("price_basis") or "unknown"
            if price_basis and price_basis != "all" and basis != price_basis:
                continue
            groups.setdefault((item.get("district") or "Chưa rõ", basis), []).append(item)

        fallback_rows: list[dict[str, Any]] = []
        for (dist, basis), items in groups.items():
            rents = [float(x["rent_vnd_month"]) for x in items if x.get("rent_vnd_month") and float(x["rent_vnd_month"]) > 0]
            vp = len(rents) or 1
            tot = len(items) or 1
            u2 = sum(1 for r in rents if r <= 2_000_000)
            u3 = sum(1 for r in rents if r <= 3_000_000)
            u4 = sum(1 for r in rents if r <= 4_000_000)
            u5 = sum(1 for r in rents if r <= 5_000_000)
            dep = sum(1 for x in items if x.get("deposit_vnd") is not None or x.get("deposit_months") is not None)
            fallback_rows.append({
                "district": dist,
                "price_basis": basis,
                "total_listings": len(items),
                "valid_price_count": len(rents),
                "under_2m_count": u2, "under_2m_pct": round(u2 / vp * 100, 2),
                "under_3m_count": u3, "under_3m_pct": round(u3 / vp * 100, 2),
                "under_4m_count": u4, "under_4m_pct": round(u4 / vp * 100, 2),
                "under_5m_count": u5, "under_5m_pct": round(u5 / vp * 100, 2),
                "listings_with_deposit_count": dep, "listings_with_deposit_pct": round(dep / tot * 100, 2),
            })
        return sorted(fallback_rows, key=lambda r: r["under_3m_pct"], reverse=True)

    def get_data_quality_stats(self) -> dict[str, Any]:
        """Fetch mart_data_quality or compute fallback matching TV2 SQL rules."""
        sb_data = self._fetch_supabase_table("mart_data_quality")
        if sb_data and isinstance(sb_data, list) and len(sb_data) > 0 and isinstance(sb_data[0], dict):
            row = sb_data[0]
            return {
                "total_records": _to_int(row.get("total_records")) or 0,
                "missing_posted_count": _to_int(row.get("missing_posted_count")) or 0,
                "missing_posted_pct": _to_float(row.get("missing_posted_pct")) or 0.0,
                "missing_area_count": _to_int(row.get("missing_area_count")) or 0,
                "missing_area_pct": _to_float(row.get("missing_area_pct")) or 0.0,
                "missing_deposit_count": _to_int(row.get("missing_deposit_count")) or 0,
                "missing_deposit_pct": _to_float(row.get("missing_deposit_pct")) or 0.0,
                "missing_fees_count": _to_int(row.get("missing_fees_count")) or 0,
                "missing_fees_pct": _to_float(row.get("missing_fees_pct")) or 0.0,
                "missing_amenities_count": _to_int(row.get("missing_amenities_count")) or 0,
                "missing_amenities_pct": _to_float(row.get("missing_amenities_pct")) or 0.0,
                "area_only_geo_count": _to_int(row.get("area_only_geo_count")) or 0,
                "area_only_geo_pct": _to_float(row.get("area_only_geo_pct")) or 0.0,
                "possible_duplicate_count": _to_int(row.get("possible_duplicate_count")) or 0,
                "possible_duplicate_pct": _to_float(row.get("possible_duplicate_pct")) or 0.0,
            }

        listings = self.get_listings_list()
        total = len(listings) or 1

        missing_posted = sum(1 for l in listings if not l.get("posted_date"))
        missing_area = sum(1 for l in listings if l.get("area_m2") is None or float(l.get("area_m2") or 0) <= 0)
        missing_deposit = sum(1 for l in listings if l.get("deposit_vnd") is None and l.get("deposit_months") is None)
        area_only_coords = sum(1 for l in listings if l.get("geo_confidence") in ("area_only", "unknown"))

        missing_fees = 0
        missing_amenities = 0
        possible_dups = 0
        for l in listings:
            fees = l.get("fees") or {}
            if not any(isinstance(v, dict) and v.get("status") in ("known", "free", "included") for v in fees.values()):
                missing_fees += 1
            amenities = l.get("amenities") or {}
            if not any(v in (True, False) for v in amenities.values()):
                missing_amenities += 1
            if "POSSIBLE_DUPLICATE" in (l.get("quality_flags") or []):
                possible_dups += 1

        return {
            "total_records": len(listings),
            "missing_posted_count": missing_posted,
            "missing_posted_pct": round(missing_posted / total * 100, 2),
            "missing_area_count": missing_area,
            "missing_area_pct": round(missing_area / total * 100, 2),
            "missing_deposit_count": missing_deposit,
            "missing_deposit_pct": round(missing_deposit / total * 100, 2),
            "missing_fees_count": missing_fees,
            "missing_fees_pct": round(missing_fees / total * 100, 2),
            "missing_amenities_count": missing_amenities,
            "missing_amenities_pct": round(missing_amenities / total * 100, 2),
            "area_only_geo_count": area_only_coords,
            "area_only_geo_pct": round(area_only_coords / total * 100, 2),
            "possible_duplicate_count": possible_dups,
            "possible_duplicate_pct": round(possible_dups / total * 100, 2),
        }

    def get_data_quality_by_source(self) -> list[dict[str, Any]]:
        """Fetch mart_data_quality_by_source or compute per-source fallback matching TV2 SQL."""
        sb_data = self._fetch_supabase_table("mart_data_quality_by_source")
        if sb_data and isinstance(sb_data, list):
            rows = [
                {
                    "source_name": row.get("source_name") or "Chưa rõ",
                    "total_records": _to_int(row.get("total_records")) or 0,
                    "missing_ward_count": _to_int(row.get("missing_ward_count")) or 0,
                    "missing_ward_pct": _to_float(row.get("missing_ward_pct")) or 0.0,
                    "missing_posted_count": _to_int(row.get("missing_posted_count")) or 0,
                    "missing_posted_pct": _to_float(row.get("missing_posted_pct")) or 0.0,
                    "missing_fees_count": _to_int(row.get("missing_fees_count")) or 0,
                    "missing_fees_pct": _to_float(row.get("missing_fees_pct")) or 0.0,
                    "missing_amenities_count": _to_int(row.get("missing_amenities_count")) or 0,
                    "missing_amenities_pct": _to_float(row.get("missing_amenities_pct")) or 0.0,
                    "suspected_duplicate_count": _to_int(row.get("suspected_duplicate_count")) or 0,
                    "suspected_duplicate_pct": _to_float(row.get("suspected_duplicate_pct")) or 0.0,
                }
                for row in sb_data
            ]
            return sorted(rows, key=lambda r: r["total_records"], reverse=True)

        by_source: dict[str, list[dict[str, Any]]] = {}
        for item in self.get_listings_list():
            by_source.setdefault(item.get("source_name") or "Chưa rõ", []).append(item)

        out: list[dict[str, Any]] = []
        for src, items in by_source.items():
            tot = len(items) or 1
            mw = sum(1 for x in items if not x.get("ward"))
            mp = sum(1 for x in items if not x.get("posted_date"))
            mf = sum(
                1 for x in items
                if not any(isinstance(v, dict) and v.get("status") in ("known", "free", "included") for v in (x.get("fees") or {}).values())
            )
            ma = sum(
                1 for x in items
                if not any(v in (True, False) for v in (x.get("amenities") or {}).values())
            )
            sd = sum(1 for x in items if x.get("duplicate_status") == "suspected")
            out.append({
                "source_name": src,
                "total_records": len(items),
                "missing_ward_count": mw, "missing_ward_pct": round(mw / tot * 100, 2),
                "missing_posted_count": mp, "missing_posted_pct": round(mp / tot * 100, 2),
                "missing_fees_count": mf, "missing_fees_pct": round(mf / tot * 100, 2),
                "missing_amenities_count": ma, "missing_amenities_pct": round(ma / tot * 100, 2),
                "suspected_duplicate_count": sd, "suspected_duplicate_pct": round(sd / tot * 100, 2),
            })
        return sorted(out, key=lambda r: r["total_records"], reverse=True)
