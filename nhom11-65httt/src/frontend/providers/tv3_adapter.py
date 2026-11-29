"""Translate the Streamlit search form and TV3 results at the provider boundary."""

import sys
from pathlib import Path

# Streamlit adds the frontend directory to sys.path when launched from app.py.
SRC_DIR = str(Path(__file__).resolve().parents[2])
if SRC_DIR not in sys.path:
    sys.path.append(SRC_DIR)


def recommend_for_frontend(preferences, listings):
    from backend.recommender.engine import load_default_config, recommend

    config = load_default_config()
    query = {
        **preferences,
        "budget_basis": preferences["price_basis"],
        "required_amenities": preferences.get("must_have_amenities", []),
        "desired_amenities": preferences.get("nice_to_have_amenities", []),
        "location": preferences.get("campus_id"),
    }
    if query.get("room_type") == "all":
        query.pop("room_type")
    if query.get("district") == "Tất cả":
        query.pop("district")
    if not query.get("filter_capacity", True):
        query.pop("occupants", None)

    sliders = preferences.get("weights")
    if sliders:
        # Keep the configured share for freshness and completeness.
        priorities = {"cost": sliders["budget"], "location": sliders["location"], "amenities": sliders["amenities"]}
        share = sum(config["weights"][key] for key in priorities)
        total = sum(priorities.values())
        for key, value in priorities.items():
            config["weights"][key] = share * value / total if total else 0.0

    try:
        result = recommend(listings, query, config)
    except ValueError as exc:
        return {"status": "invalid_request", "version": config["algorithm_version"], "errors": [str(exc)]}

    items = [
        {
            "listing_id": row["listing_id"],
            "rank": rank,
            "score": row["score"],
            "score_components": row["components"],
            "reasons": row["explanation"]["positive_reasons"],
            "warnings": row["explanation"]["tradeoffs"],
        }
        for rank, row in enumerate(result["recommendations"], start=1)
    ]
    return {
        "status": "ok" if items else "no_match",
        "version": result["algorithm_version"],
        "candidate_count": result["eligible_count"],
        "items": items,
    }
