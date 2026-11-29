
import json
import numpy as np
import pandas as pd

from sklearn.cluster import KMeans
from sklearn.impute import SimpleImputer
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

from .data_repository import DataRepository


AMENITIES = [
    "air_conditioner", "balcony", "kitchen", "parking",
    "private_bathroom", "washer", "water_heater", "wifi"
]


def build_clustering_data(df):
    """Tạo các đặc trưng cho phân khúc thị trường."""

    data = df.copy()

    data["rent_vnd_month"] = pd.to_numeric(
        data["rent_vnd_month"], errors="coerce"
    )
    data["area_m2"] = pd.to_numeric(
        data["area_m2"], errors="coerce"
    )

    data["rent_per_m2"] = (
        data["rent_vnd_month"] / data["area_m2"]
    )

    known_counts = []
    yes_counts = []

    for value in data["amenities_json"]:
        try:
            item = json.loads(value) if isinstance(value, str) else {}
            if not isinstance(item, dict):
                item = {}
        except (ValueError, TypeError):
            item = {}

        known = [
            item.get(key) for key in AMENITIES
            if item.get(key) is True or item.get(key) is False
        ]

        known_counts.append(len(known))
        yes_counts.append(sum(value is True for value in known))

    data["known_amenities"] = known_counts
    data["yes_amenities"] = yes_counts

    return data


def run_market_clustering():
    df = DataRepository().get_ml_price_data()
    data = build_clustering_data(df)

    features = [
        "rent_vnd_month",
        "area_m2",
        "rent_per_m2",
        "known_amenities",
    ]

    X = data[features].replace(
        [np.inf, -np.inf], np.nan
    )

    imputer = SimpleImputer(strategy="median")
    scaler = StandardScaler()

    X_scaled = scaler.fit_transform(
        imputer.fit_transform(X)
    )

    evaluations = []

    for k in [3, 4]:
        model = KMeans(
            n_clusters=k,
            random_state=42,
            n_init=20
        )

        labels = model.fit_predict(X_scaled)

        evaluations.append({
            "k": k,
            "silhouette_score": round(
                float(silhouette_score(X_scaled, labels)), 4
            ),
            "model": model,
            "labels": labels,
        })

    best = max(
        evaluations,
        key=lambda item: item["silhouette_score"]
    )

    data["cluster"] = best["labels"]

    profiles = []

    for cluster_id, group in data.groupby("cluster"):
        profiles.append({
            "cluster_id": int(cluster_id),
            "listing_count": int(len(group)),
            "median_rent": round(
                float(group["rent_vnd_month"].median()), 0
            ),
            "median_area": round(
                float(group["area_m2"].median()), 2
            ),
            "median_rent_per_m2": round(
                float(group["rent_per_m2"].median()), 0
            ),
            "average_known_amenities": round(
                float(group["known_amenities"].mean()), 2
            ),
        })

    return {
        "method": "KMeans",
        "features": features,
        "dataset_size": int(len(data)),
        "evaluations": [
            {
                "k": item["k"],
                "silhouette_score": item["silhouette_score"],
            }
            for item in evaluations
        ],
        "selected_k": best["k"],
        "selected_silhouette": best["silhouette_score"],
        "segments": profiles,
    }


if __name__ == "__main__":
    import pprint
    pprint.pp(run_market_clustering())
