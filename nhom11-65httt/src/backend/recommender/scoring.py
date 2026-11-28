from datetime import date, datetime
from math import isfinite

DEFAULT_WEIGHTS = {
    "cost": 0.35,
    "location": 0.25,
    "amenities": 0.20,
    "freshness": 0.10,
    "completeness": 0.10,
}

def clamp(value, low=0.0, high=1.0):
    return max(low, min(high, value))

def _number(value):
    try:
        x = float(value)
        return x if isfinite(x) else None
    except (TypeError, ValueError):
        return None

def _age_days(item, as_of):
    observed = item.get("observed_at")
    if not observed:
        return None
    try:
        observed_date = datetime.fromisoformat(str(observed)).date()
        reference = date.fromisoformat(as_of) if isinstance(as_of, str) else as_of
        return max(0, (reference - observed_date).days)
    except (TypeError, ValueError):
        return None

def score_listing(item, preferences, config):
    weights = dict(config.get("weights", DEFAULT_WEIGHTS))
    for key, value in weights.items():
        n = _number(value)
        if n is None or n < 0:
            raise ValueError(f"Trọng số {key} phải là số không âm.")
        weights[key] = n

    # Disable unsupported criteria globally, then normalize once for every listing.
    active = dict(weights)
    if not preferences.get("location") or _number(item.get("distance_km")) is None:
        active["location"] = 0.0
    if not preferences.get("desired_amenities"):
        active["amenities"] = 0.0

    total_weight = sum(active.values())
    if total_weight <= 0:
        raise ValueError("Tổng trọng số tiêu chí đang hoạt động phải lớn hơn 0.")
    active = {k: v / total_weight for k, v in active.items()}

    budget = float(preferences["budget_vnd"])
    price = _number(item.get("price_vnd"))
    cost_score = clamp(1 - price / budget) if price is not None else 0.0

    radius = _number(preferences.get("radius_km")) or _number(config.get("location_reference_km"))
    distance = _number(item.get("distance_km"))
    location_score = clamp(1 - distance / radius) if distance is not None and radius and radius > 0 else 0.0

    desired = preferences.get("desired_amenities", [])
    amenity_map = item.get("amenities") or {}
    amenity_score = (
        sum(1 for name in desired if amenity_map.get(name) is True) / len(desired)
        if desired else 0.0
    )

    age = _age_days(item, preferences.get("as_of", date.today().isoformat()))
    threshold = float(config.get("freshness_threshold_days", 30))
    freshness_score = clamp(1 - age / threshold) if age is not None and threshold > 0 else 0.0

    completeness_fields = config.get("completeness_fields", [
        "price_vnd", "area_m2", "address", "distance_km", "observed_at", "amenities"
    ])
    known = sum(
        1 for field in completeness_fields
        if item.get(field) is not None and item.get(field) != ""
    )
    completeness_score = known / len(completeness_fields) if completeness_fields else 1.0

    components = {
        "cost": cost_score,
        "location": location_score,
        "amenities": amenity_score,
        "freshness": freshness_score,
        "completeness": completeness_score,
    }
    total = 100 * sum(active[k] * components[k] for k in active)
    return {
        "score": round(total, 2),
        "components": {k: round(v, 4) for k, v in components.items()},
        "effective_weights": {k: round(v, 6) for k, v in active.items()},
        "warnings": [
            f"Thiếu dữ liệu {k}, tiêu chí được chấm 0 điểm"
            for k, v in components.items()
            if v == 0 and active.get(k, 0) > 0
        ],
    }
