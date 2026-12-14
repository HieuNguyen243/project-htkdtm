"""Exact published-batch provider. CSV is available only as an explicit mode."""
import json
import math
from typing import Any

from ai.collection_batches import DEFAULT_ROOT, load_batch_records
from bi.batch_repository import DatabaseBatchRepository, BatchUnavailable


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
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (ValueError, TypeError):
        return None


def _to_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(float(value))
    except (ValueError, TypeError, OverflowError):
        return None


class BatchProvider:
    def __init__(self, batch, root=DEFAULT_ROOT, *, repository=None, data_source="database"):
        self.batch = batch
        if data_source not in {"database","csv"}:
            raise ValueError("Unsupported portal data source")
        self.data_source = data_source
        self.repository = repository
        if data_source == "database":
            self.repository = repository or DatabaseBatchRepository()
            self.batch = self.repository.get_batch(batch["id"])
            rows = self.repository.get_listings(batch["id"])
            if any(r.get("batch_id")!=batch["id"] or r.get("data_origin")!="real" for r in rows):
                raise BatchUnavailable("Kết quả truy vấn không thuộc đợt đang chọn.")
        else:
            rows = load_batch_records(batch, root)
        self._cached_listings = {row["listing_id"]: self._normalize_listing_row(row) for row in rows}

    @staticmethod
    def _normalize_listing_row(row: dict[str, Any]) -> dict[str, Any]:
        """Normalize published PostgreSQL rows and historical CSV values."""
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

    @classmethod
    def from_records(cls, records):
        """Use an explicitly supplied in-memory slice."""
        provider = cls.__new__(cls)
        provider.repository = None
        provider.data_source = "csv"
        provider._cached_listings = {row["listing_id"]: cls._normalize_listing_row(row) for row in records}
        return provider

    def get_listings_list(self):
        return list(self._cached_listings.values())

    def get_listings_dict(self):
        return self._cached_listings

    def get_status_summary(self):
        batch = getattr(self, "batch", {})
        return {
            "source": batch.get("label", "CSV"),
            "connection_mode": "supabase_pg_batch" if self.data_source == "database" else "csv_explicit",
            "is_supabase": self.data_source == "database",
            "published_at": batch.get("published_at"),
            "total_listings": len(self._cached_listings),
            "data_origin": "real",
            "batch_id": batch.get("id"),
        }
