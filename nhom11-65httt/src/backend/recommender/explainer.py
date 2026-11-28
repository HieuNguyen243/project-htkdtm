def explain(item, scoring, preferences):
    reasons = []
    budget = float(preferences["budget_vnd"])
    price = item.get("price_vnd")
    if price is not None:
        ratio = float(price) / budget
        if ratio <= 0.7:
            reasons.append("Giá thuê thấp hơn đáng kể so với ngân sách")
        elif ratio <= 0.9:
            reasons.append("Giá thuê nằm trong ngân sách")
        else:
            reasons.append("Giá thuê gần mức ngân sách tối đa")

    distance = item.get("distance_km")
    if distance is not None:
        reasons.append(f"Cách địa điểm tham chiếu khoảng {float(distance):.2f} km")

    amenities = item.get("amenities") or {}
    matched = [a for a in preferences.get("desired_amenities", []) if amenities.get(a) is True]
    if matched:
        reasons.append("Có tiện ích mong muốn: " + ", ".join(matched))

    missing = [a for a in preferences.get("desired_amenities", []) if amenities.get(a) is None]
    if missing:
        reasons.append("Chưa có thông tin xác nhận về: " + ", ".join(missing))

    return {
        "positive_reasons": reasons,
        "tradeoffs": scoring.get("warnings", []),
        "notice": "Điểm số thể hiện mức độ phù hợp theo dữ liệu đầu vào, không bảo đảm phòng còn trống."
    }
