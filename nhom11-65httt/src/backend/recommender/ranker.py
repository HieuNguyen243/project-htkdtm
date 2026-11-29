from .scoring import effective_weights, score_listing
from .explainer import explain

def rank_listings(listings, preferences, config):
    ranked = []
    weights = effective_weights(preferences, config)
    for item in listings:
        scoring = score_listing(item, preferences, config, weights=weights)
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
