"""Search the complete crawl with locally computed document vectors."""

import csv
import json
from functools import lru_cache
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[3] / "data"
FILES = ("listings_all.csv", "thuephongtro_rooms_historical.csv")


def _read_rows(path):
    if not path.is_file():
        return []
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _description(row):
    fields = ("listing_id", "source_name", "source_record_key", "title", "description_clean",
              "district", "ward", "address_clean", "address", "room_type", "price_raw",
              "rent_vnd_month", "amenities_json", "amenities")
    return " ".join(str(row.get(name) or "") for name in fields)


@lru_cache(maxsize=2)
def _build_index(version):
    from sklearn.decomposition import TruncatedSVD
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.preprocessing import normalize
    rows = []
    for filename in FILES:
        rows.extend(_read_rows(DATA_DIR / filename))
    # The normalized export contains the three current crawl sources. Historical
    # records supply the fourth source without duplicating current listings.
    documents = [_description(row) for row in rows]
    if not rows or not any(text.strip() for text in documents):
        raise ValueError("Empty search corpus")
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), min_df=1,
                                 max_features=12000, sublinear_tf=True)
    sparse = vectorizer.fit_transform(documents)
    dimensions = min(64, sparse.shape[0] - 1, sparse.shape[1] - 1)
    projector = TruncatedSVD(n_components=dimensions, random_state=42) if dimensions >= 2 else None
    dense = normalize(projector.fit_transform(sparse)) if projector else None
    return rows, vectorizer, projector, dense, sparse


def retrieve_crawl(question, top_k=6):
    """Search every crawled record, including rejected and historical records."""
    import numpy as np
    version = tuple((name, path.stat().st_mtime_ns, path.stat().st_size)
                    for name in FILES if (path := DATA_DIR / name).is_file())
    if not version:
        return {"indexed_count": 0, "retrieval_method": "unavailable", "results": [], "status": "unavailable"}
    try:
        from sklearn.preprocessing import normalize
        rows, vectorizer, projector, dense, sparse = _build_index(version)
        query_sparse = vectorizer.transform([question])
        sparse_scores = (sparse @ query_sparse.T).toarray().ravel()
        if projector:
            query_dense = normalize(projector.transform(query_sparse))[0]
            scores = 0.7 * (dense @ query_dense) + 0.3 * sparse_scores
        else:
            scores = sparse_scores
        method = "TF-IDF + truncated SVD vectors" if projector else "TF-IDF"
    except ImportError:
        rows = [row for name in FILES for row in _read_rows(DATA_DIR / name)]
        terms = set(question.lower().split())
        scores = np.asarray([len(terms.intersection(_description(row).lower().split())) for row in rows])
        method = "keyword fallback (scikit-learn unavailable)"
    # Exact IDs must remain findable even when many records share the same area or title.
    query_lower = question.lower()
    for index, row in enumerate(rows):
        record_key = str(row.get("source_record_key") or "").lower()
        listing_id = str(row.get("listing_id") or "").lower()
        if (listing_id and listing_id in query_lower) or (record_key and record_key in query_lower):
            scores[index] += 2.0
    ranked = np.argsort(scores)[::-1][:top_k]
    output = []
    for index in ranked:
        if scores[index] <= 0:
            continue
        row = rows[index]
        try:
            flags = json.loads(row.get("quality_flags_json") or "[]")
            flags = flags if isinstance(flags, list) else []
        except (ValueError, TypeError):
            flags = []
        output.append({
            "listing_id": row["listing_id"],
            "source_name": row.get("source_name"),
            "title": row.get("title"),
            "description_excerpt": (row.get("description_clean") or "")[:450],
            "district": row.get("district"), "ward": row.get("ward"),
            "rent_vnd_month": row.get("rent_vnd_month"),
            "area_m2": row.get("area_m2"),
            "source_url": row.get("source_url"),
            "record_status": row.get("record_status") or "historical",
            "listing_status": row.get("listing_status"),
            "duplicate_status": row.get("duplicate_status") or "unknown",
            "quality_flags": flags,
            "similarity": round(float(scores[index]), 4),
        })
    return {"indexed_count": len(rows), "retrieval_method": method,
            "results": output}
