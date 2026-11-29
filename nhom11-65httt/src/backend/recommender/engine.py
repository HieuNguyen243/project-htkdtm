import json
from pathlib import Path
from .filters import filter_listings
from .ranker import rank_listings

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "default_config.json"


def load_default_config():
    return json.loads(DEFAULT_CONFIG_PATH.read_text(encoding="utf-8"))


def recommend(listings, preferences, config=None):
    """Main public API: recommend(listings, preferences, config=None) -> dict."""
    if config is None:
        config = load_default_config()

    if preferences.get("cost_mode", "rent_only") != "rent_only":
        raise ValueError("TV3 hiện chỉ hỗ trợ ngân sách theo tiền thuê niêm yết.")

    top_k = preferences.get("top_k", 5)
    if not isinstance(top_k, int) or isinstance(top_k, bool) or top_k <= 0:
        raise ValueError("top_k phải là số nguyên dương.")
    if top_k > int(config.get("max_top_k", 20)):
        raise ValueError(f"top_k không được vượt quá {config.get('max_top_k', 20)}.")

    eligible, rejected = filter_listings(listings, preferences)
    ranked = rank_listings(eligible, preferences, config)
    return {
        "algorithm_version": config.get("algorithm_version", "1.0.0"),
        "total_input": len(listings),
        "eligible_count": len(eligible),
        "rejected_count": len(rejected),
        "recommendations": ranked[:top_k],
        "rejected": rejected,
        "metadata": {
            "as_of": preferences.get("as_of"),
            "budget_basis": preferences.get("budget_basis", "room"),
            "cost_mode": preferences.get("cost_mode", "rent_only"),
            "note": "MVP tính theo giá thuê; không tự coi phí chưa biết là 0."
        }
    }
