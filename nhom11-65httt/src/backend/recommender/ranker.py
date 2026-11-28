from .scoring import score_listing
from .explainer import explain

def rank_listings(listings, preferences, config):
    ranked = []
    for item in listings:
        scoring = score_listing(item, preferences, config)
        ranked.append({
            "listing_id": item.get("listing_id"),
            "score": scoring["score"],
            "components": scoring["components"],
            "effective_weights": scoring["effective_weights"],
            "explanation": explain(item, scoring, preferences),
            "listing": item,
        })
    # Stable deterministic tie-break: score descending, then listing_id ascending.
    ranked.sort(key=lambda row: (-row["score"], str(row["listing_id"] or "")))
    return ranked
