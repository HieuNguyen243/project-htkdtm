"""CSV schema validation and listing loader for the rental analysis frontend."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from config import REQUIRED_LISTING_COLUMNS


class ProviderError(Exception):
    """Raised when input files violate the expected listing contract."""


def _parse_json_field(raw_value: str, fallback: Any) -> Any:
    if not raw_value or not raw_value.strip():
        return fallback
    try:
        return json.loads(raw_value)
    except json.JSONDecodeError:
        return fallback


def _parse_optional_float(raw_value: str) -> float | None:
    if raw_value is None or str(raw_value).strip() == "":
        return None
    try:
        return float(raw_value)
    except ValueError:
        return None


def _parse_optional_int(raw_value: str) -> int | None:
    if raw_value is None or str(raw_value).strip() == "":
        return None
    try:
        return int(float(raw_value))
    except ValueError:
        return None


def load_listings_csv(csv_path: Path) -> dict[str, dict[str, Any]]:
    """Load listings CSV into a dict keyed strictly by listing_id."""
    if not csv_path.exists():
        raise ProviderError(f"Không tìm thấy tệp dữ liệu danh sách phòng: {csv_path.name}")

    listings_by_id: dict[str, dict[str, Any]] = {}
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ProviderError("Tệp CSV danh sách phòng rỗng hoặc thiếu dòng tiêu đề.")

        missing_cols = [col for col in REQUIRED_LISTING_COLUMNS if col not in reader.fieldnames]
        if missing_cols:
            raise ProviderError(f"Tệp CSV thiếu cột bắt buộc theo schema: {', '.join(missing_cols)}")

        for row in reader:
            listing_id = (row.get("listing_id") or "").strip()
            if not listing_id:
                continue
            listings_by_id[listing_id] = {
                "listing_id": listing_id,
                "source_name": (row.get("source_name") or "").strip(),
                "source_url": (row.get("source_url") or "").strip(),
                "collected_at": (row.get("collected_at") or "").strip(),
                "posted_date": (row.get("posted_date") or "").strip(),
                "title": (row.get("title") or "").strip(),
                "description_clean": (row.get("description_clean") or "").strip(),
                "room_type": (row.get("room_type") or "").strip(),
                "area_m2": _parse_optional_float(row.get("area_m2", "")),
                "rent_vnd_month": _parse_optional_float(row.get("rent_vnd_month", "")),
                "price_basis": (row.get("price_basis") or "").strip(),
                "deposit_vnd": _parse_optional_float(row.get("deposit_vnd", "")),
                "deposit_months": _parse_optional_float(row.get("deposit_months", "")),
                "fees": _parse_json_field(row.get("fees_json", ""), {}),
                "amenities": _parse_json_field(row.get("amenities_json", ""), {}),
                "district": (row.get("district") or "").strip(),
                "ward": (row.get("ward") or "").strip(),
                "address_clean": (row.get("address_clean") or "").strip(),
                "latitude": _parse_optional_float(row.get("latitude", "")),
                "longitude": _parse_optional_float(row.get("longitude", "")),
                "geo_confidence": (row.get("geo_confidence") or "unknown").strip(),
                "max_occupants": _parse_optional_int(row.get("max_occupants", "")),
                "record_status": row.get("record_status"),
                "is_representative": row.get("is_representative"),
                "duplicate_status": row.get("duplicate_status"),
                "quality_flags": _parse_json_field(row.get("quality_flags_json", ""), []),
            }
    return listings_by_id
