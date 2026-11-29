import json
from math import isfinite

def _valid_number(value):
    if isinstance(value, bool):
        return False
    try:
        x = float(value)
        return isfinite(x)
    except (TypeError, ValueError):
        return False


def _normalize_tv1(item):
    """Accept TV1 CSV rows and the parsed listing records used by Streamlit."""
    if "rent_vnd_month" not in item:
        return item

    amenities = item.get("amenities", item.get("amenities_json")) or {}
    if isinstance(amenities, str):
        amenities = json.loads(amenities)
    return {
        **item,
        "price_vnd": item["rent_vnd_month"],
        "capacity": item.get("max_occupants"),
        "observed_at": item.get("collected_at"),
        "address": item.get("address_clean"),
        "amenities": amenities,
        "quality_status": item.get("record_status"),
        # A confirmed duplicate group still has one publishable representative.
        "is_duplicate": str(item.get("is_representative")).lower() == "false",
    }


def filter_listings(listings, preferences):
    """Return (eligible, rejected). Unknown evidence never satisfies a hard constraint."""
    budget = preferences.get("budget_vnd")
    if not _valid_number(budget) or float(budget) <= 0:
        raise ValueError("budget_vnd phải là số lớn hơn 0.")

    basis = preferences.get("budget_basis", "room")
    if basis not in ("room", "person"):
        raise ValueError("budget_basis chỉ nhận 'room' hoặc 'person'.")

    radius = preferences.get("radius_km")
    target = preferences.get("location")
    if radius is not None and (not _valid_number(radius) or float(radius) <= 0):
        raise ValueError("radius_km phải lớn hơn 0.")
    if radius is not None and not target:
        raise ValueError("Cần location khi sử dụng radius_km.")

    required = set(preferences.get("required_amenities", []))
    room_type = preferences.get("room_type")
    min_occupants = preferences.get("occupants")
    eligible, rejected = [], []

    for item in listings:
        item = _normalize_tv1(item)
        reasons = []
        price = item.get("price_vnd")
        item_basis = item.get("price_basis", "room")

        if not _valid_number(price) or float(price) <= 0:
            reasons.append("Không có giá thuê hợp lệ")
        elif item_basis != basis:
            reasons.append(f"Giá không cùng đơn vị ngân sách ({item_basis} != {basis})")
        elif float(price) > float(budget):
            reasons.append("Vượt ngân sách")

        if room_type and item.get("room_type") != room_type:
            reasons.append("Không đúng loại phòng")

        if preferences.get("district") and item.get("district") != preferences["district"]:
            reasons.append("Ngoài quận đã chọn")

        if min_occupants is not None:
            capacity = item.get("capacity")
            if not _valid_number(capacity) or float(capacity) < float(min_occupants):
                reasons.append("Không đủ sức chứa hoặc chưa có dữ liệu sức chứa")

        if required:
            amenities = item.get("amenities") or {}
            for amenity in sorted(required):
                if amenities.get(amenity) is not True:
                    state = "chưa có" if amenities.get(amenity) is False else "chưa rõ"
                    reasons.append(f"Tiện ích bắt buộc '{amenity}' {state}")

        if radius is not None:
            distance = item.get("distance_km")
            if not _valid_number(distance):
                reasons.append("Thiếu khoảng cách đủ tin cậy để lọc bán kính")
            elif float(distance) > float(radius):
                reasons.append("Ngoài bán kính yêu cầu")

        if item.get("is_duplicate") is True:
            reasons.append("Tin đăng đã được đánh dấu trùng lặp")
        if item.get("quality_status") in ("rejected", "needs_review"):
            reasons.append("Tin đăng không đạt điều kiện chất lượng dữ liệu")

        if reasons:
            rejected.append({"listing_id": item.get("listing_id"), "reasons": reasons})
        else:
            eligible.append(item)

    return eligible, rejected
