"""Safe formatting helpers for prices, fees, 3-state amenities, coordinates, and URLs."""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import urlparse

from config import AMENITIES, PRICE_BASIS_LABELS, ROOM_TYPES

FEE_LABELS_NESTED: dict[str, tuple[str, str]] = {
    "electricity": ("Tiền điện", "đ/kWh"),
    "water": ("Tiền nước", "đ/m³"),
    "service": ("Phí dịch vụ chung", "đ/tháng"),
    "parking": ("Phí gửi xe", "đ/tháng"),
    "internet": ("Internet/Wi-Fi", "đ/tháng"),
}

# Legacy flat keys mapping for compatibility
FEE_LABELS_FLAT: dict[str, tuple[str, str]] = {
    "electricity_vnd_kwh": ("Tiền điện", "đ/kWh"),
    "water_vnd_m3": ("Tiền nước (theo khối)", "đ/m³"),
    "water_vnd_person": ("Tiền nước (theo người)", "đ/người/tháng"),
    "internet_vnd_month": ("Internet/Wi-Fi", "đ/tháng"),
    "service_vnd_month": ("Phí dịch vụ chung", "đ/tháng"),
    "parking_vnd_month": ("Phí gửi xe", "đ/tháng"),
}

FEE_LABELS = {**FEE_LABELS_FLAT, **FEE_LABELS_NESTED}

UNIT_LABELS: dict[str, str] = {
    "vnd_per_kwh": "đ/kWh",
    "vnd_per_m3": "đ/m³",
    "vnd_per_person_month": "đ/người/tháng",
    "vnd_per_room_month": "đ/phòng/tháng",
    "vnd_per_vehicle_month": "đ/xe/tháng",
    "vnd_per_month": "đ/tháng",
}

# 4 standard geo confidence codes from TV1 ETL rules
GEO_CONFIDENCE_LABELS: dict[str, str] = {
    "confirmed": "Tọa độ xác nhận chính xác (Số nhà/Ngõ)",
    "approximate": "Tọa độ xấp xỉ (Đường/Phố)",
    "area_only": "Chỉ biết khu vực/quận (Chưa định vị điểm cụ thể)",
    "unknown": "Chưa xác định tọa độ",
    # Legacy fallbacks
    "exact": "Tọa độ chính xác theo địa chỉ",
    "ward_centroid": "Điểm đại diện cấp phường (không phải vị trí chính xác)",
    "district_centroid": "Điểm đại diện cấp quận (chỉ mang tính tham khảo)",
}


def format_vnd(amount: float | int | None) -> str:
    """Format VND amount or explicitly indicate missing data."""
    if amount is None:
        return "Chưa có dữ liệu"
    return f"{int(round(amount)):,}".replace(",", ".") + " đ"


def format_price_with_basis(rent_vnd: float | None, price_basis: str) -> str:
    """Display rent along with explicit price basis (per room vs per person)."""
    if rent_vnd is None:
        return "Chưa có dữ liệu"
    basis_suffix = "/người/tháng" if price_basis == "person" else "/phòng/tháng"
    return f"{format_vnd(rent_vnd)} {basis_suffix}"


def format_deposit(deposit_vnd: float | None, deposit_months: float | None) -> str:
    """Keep deposit strictly separate from monthly recurring rent/fees."""
    if deposit_vnd is not None:
        if deposit_months is not None:
            return f"{format_vnd(deposit_vnd)} ({deposit_months:g} tháng)"
        return format_vnd(deposit_vnd)
    if deposit_months is not None:
        return f"{deposit_months:g} tháng tiền phòng"
    return "Chưa có dữ liệu"


def format_fees_breakdown(fees: dict[str, Any] | str | None) -> list[tuple[str, str]]:
    """Return human-readable fee rows supporting TV1 nested fee dict/json and legacy flat keys.

    TV1 nested structure:
    {"electricity": {"amount": 4000, "status": "known", "unit": "vnd_per_kwh"}, "parking": {"status": "free"}, ...}
    """
    if not fees:
        return [("Các khoản phí (điện, nước, dịch vụ)", "Chưa có dữ liệu")]

    if isinstance(fees, str):
        try:
            fees = json.loads(fees)
        except Exception:
            return [("Các khoản phí (điện, nước, dịch vụ)", "Chưa có dữ liệu")]

    if not isinstance(fees, dict):
        return [("Các khoản phí (điện, nước, dịch vụ)", "Chưa có dữ liệu")]

    rows: list[tuple[str, str]] = []

    # 1. Check TV1 nested fees format
    has_known_or_free = False
    for key, (label, default_unit) in FEE_LABELS_NESTED.items():
        entry = fees.get(key)
        if isinstance(entry, dict):
            status = entry.get("status")
            amount = entry.get("amount")
            unit_code = entry.get("unit") or ""
            unit_str = UNIT_LABELS.get(unit_code, default_unit)

            if status == "free":
                has_known_or_free = True
                rows.append((label, "Miễn phí"))
            elif status == "included":
                has_known_or_free = True
                rows.append((label, "Đã bao gồm trong giá phòng"))
            elif status == "known" and amount is not None:
                has_known_or_free = True
                rows.append((label, f"{int(round(amount)):,}".replace(",", ".") + f" {unit_str}"))
            elif status == "unknown":
                rows.append((label, "Chưa rõ / Thỏa thuận"))
            elif amount is not None:
                has_known_or_free = True
                rows.append((label, f"{int(round(amount)):,}".replace(",", ".") + f" {unit_str}"))

    # 2. Check legacy flat format if no nested entries found
    if not rows:
        for key, (label, unit) in FEE_LABELS_FLAT.items():
            val = fees.get(key)
            if val is not None:
                has_known_or_free = True
                if isinstance(val, (int, float)):
                    rows.append((label, f"{int(round(val)):,}".replace(",", ".") + f" {unit}"))
                else:
                    rows.append((label, str(val)))

    if not rows or not has_known_or_free:
        return [("Các khoản phí (điện, nước, dịch vụ)", "Chưa có thông tin biểu phí cụ thể")]

    return rows


def format_amenity_state(value: Any) -> str:
    """Distinguish True ('Có'), False ('Không có'), and None ('Chưa biết')."""
    if value is True:
        return "Có"
    if value is False:
        return "Không có"
    return "Chưa biết"


def build_amenity_rows(amenities: dict[str, Any] | str | None) -> list[tuple[str, str]]:
    """Build 3-state amenity table rows using the standard catalog."""
    if isinstance(amenities, str):
        try:
            amenities = json.loads(amenities)
        except Exception:
            amenities = {}
    amenities = amenities or {}
    return [
        (label, format_amenity_state(amenities.get(code)))
        for code, label in AMENITIES.items()
    ]


def is_safe_http_url(url: str | None) -> bool:
    """Accept only http/https URLs; reject javascript:, data:, or malformed links."""
    if not url or not isinstance(url, str):
        return False
    parsed = urlparse(url.strip())
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def has_usable_coordinates(listing: dict[str, Any]) -> bool:
    """Return True only when lat/lon are valid non-(0,0) coordinates and confidence is known."""
    lat = listing.get("latitude")
    lon = listing.get("longitude")
    conf = listing.get("geo_confidence", "unknown")
    if lat is None or lon is None or conf in ("unknown", "area_only"):
        return False
    try:
        lat_f = float(lat)
        lon_f = float(lon)
    except (ValueError, TypeError):
        return False
    if lat_f == 0.0 and lon_f == 0.0:
        return False
    return -90.0 <= lat_f <= 90.0 and -180.0 <= lon_f <= 180.0


def format_room_type(room_type_code: str) -> str:
    """Map room_type code to Vietnamese label."""
    return ROOM_TYPES.get(room_type_code, room_type_code or "Chưa rõ")


def format_price_basis_label(price_basis: str) -> str:
    """Map price_basis code to clear Vietnamese label."""
    return PRICE_BASIS_LABELS.get(price_basis, price_basis or "Chưa rõ")


# 9+ standard quality flag codes from quality_flag_catalog.csv + ETL
QUALITY_FLAG_LABELS: dict[str, str] = {
    # Standard uppercase catalog codes
    "GEO_AREA_ONLY": "Chỉ biết khu vực, chưa có tọa độ điểm phòng",
    "MISSING_POSTED_AT": "Thiếu ngày đăng bài từ nguồn",
    "POSSIBLE_DUPLICATE": "Nghi ngờ trùng lặp với tin khác",
    "CONTACT_REDACTED": "Thông tin liên hệ đã được che/bảo vệ",
    "GEO_APPROXIMATE": "Tọa độ xấp xỉ cấp đường/phố",
    "MISSING_PRICE": "Không xác định được giá thuê tháng",
    "UNKNOWN_PRICE_BASIS": "Không rõ giá thuê theo phòng hay người",
    "AMBIGUOUS_PRICE": "Có nhiều mức giá không rõ căn cứ",
    "MISSING_AREA": "Không có thông tin diện tích phòng",
    "DISTRICT_UNCONFIRMED": "Tên quận chưa đối chiếu được với địa chỉ",
    "EXPIRED_AD": "Tin đăng đã hết hạn",
    "NON_ROOM": "Không phải phòng cho thuê",
    "MISSING_EXPIRY": "Thiếu ngày hết hạn tin đăng",
    "MISSING_EXTRACTED_AT": "Thiếu thời gian bóc tách",
    "UNTRUSTED_URL": "URL nguồn chưa xác thực",
    "MISSING_COLLECTED_AT": "Thiếu thời gian thu thập",
    "GEO_UNKNOWN": "Không xác định được tọa độ",
    "MISSING_FEE_INFO": "Thiếu thông tin biểu phí phụ trội (điện/nước/dịch vụ)",
    "duplicate_status_suspected": "Nghi ngờ trùng lặp (duplicate_status=suspected)",
    "duplicate_status_confirmed": "Đã xác nhận trùng lặp (duplicate_status=confirmed)",
    # Legacy lowercase keys for backward test compatibility
    "missing_fees": "Thiếu thông tin phí (điện/nước/dịch vụ)",
    "missing_coordinates": "Thiếu tọa độ bản đồ",
    "price_per_person": "Giá niêm yết theo người (khác cơ sở theo phòng)",
    "suspected_duplicate": "Nghi ngờ trùng lặp tin đăng từ nguồn thu thập",
}


def format_quality_flags(flags: list[str] | str | None) -> list[str]:
    """Translate TV1 quality flag codes into clear Vietnamese warnings."""
    if not flags:
        return []
    if isinstance(flags, str):
        try:
            flags = json.loads(flags)
        except Exception:
            flags = [flags]
    return [QUALITY_FLAG_LABELS.get(flag, f"Cờ dữ liệu: {flag}") for flag in flags]


def count_missing_fields(listing: dict[str, Any]) -> int:
    """Count key decision fields that are missing/unknown according to TV1 clean standards.

    - Thiếu diện tích: area_m2 is None or <= 0
    - Thiếu tiền cọc: cả deposit_vnd và deposit_months đều None
    - Thiếu phí: không có khoản phí nào có status in ('known', 'free', 'included')
    - Thiếu tọa độ: geo_confidence in ('area_only', 'unknown') hoặc lat/lon rỗng
    - Thiếu tiện ích: toàn bộ 8 tiện ích đều là None (chưa biết gì)
    """
    missing = 0
    # 1. Area
    area = listing.get("area_m2")
    if area is None or float(area or 0) <= 0:
        missing += 1

    # 2. Deposit
    if listing.get("deposit_vnd") is None and listing.get("deposit_months") is None:
        missing += 1

    # 3. Fees: missing if no fee has known/free/included status
    fees = listing.get("fees") or listing.get("fees_json")
    if isinstance(fees, str):
        try:
            fees = json.loads(fees)
        except Exception:
            fees = {}
    fees = fees or {}

    has_known_fee = False
    if isinstance(fees, dict):
        for k, v in fees.items():
            if isinstance(v, dict):
                st = v.get("status")
                if st in ("known", "free", "included") or (v.get("amount") is not None and st != "unknown"):
                    has_known_fee = True
                    break
            elif isinstance(v, (int, float)) and v > 0:
                has_known_fee = True
                break
    if not has_known_fee:
        missing += 1

    # 4. Coordinates / Geo
    conf = listing.get("geo_confidence", "unknown")
    lat = listing.get("latitude")
    lon = listing.get("longitude")
    if conf in ("unknown", "area_only") or lat is None or lon is None:
        missing += 1

    # 5. Amenities: missing when ALL amenities are None (or empty)
    amenities = listing.get("amenities") or listing.get("amenities_json")
    if isinstance(amenities, str):
        try:
            amenities = json.loads(amenities)
        except Exception:
            amenities = {}
    amenities = amenities or {}
    if not amenities or all(amenities.get(code) is None for code in AMENITIES):
        missing += 1

    return missing


def check_superset_health(base_url: str, timeout: float = 1.0) -> bool:
    """Check whether Apache Superset is reachable on the specified base URL."""
    if not is_safe_http_url(base_url):
        return False
    health_url = f"{base_url.rstrip('/')}/health"
    try:
        import urllib.request
        req = urllib.request.Request(
            health_url,
            headers={"User-Agent": "Streamlit-TV4-HealthChecker"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return response.status in (200, 302)
    except Exception:
        return False


