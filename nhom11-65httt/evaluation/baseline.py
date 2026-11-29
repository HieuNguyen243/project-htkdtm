def rent_only_baseline(eligible_listings, top_k):
    """Baseline: same eligible set, sorted by rent ascending, then listing_id."""
    return sorted(
        eligible_listings,
        key=lambda x: (float(x["price_vnd"]), str(x.get("listing_id", "")))
    )[:top_k]
