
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
        if isinstance(value, dict):
            item = value
        else:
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


def run_market_clustering(repository=None, min_valid_area=5.0):
    repository = repository or DataRepository()
    raw_df = repository.get_ml_price_data()
    valid_df = raw_df[raw_df["area_m2"] >= float(min_valid_area)].copy()
    excluded_area_outliers = int(len(raw_df) - len(valid_df))

    if len(valid_df) < 4:
        return {
            "method": "KMeans",
            "features": ["rent_vnd_month", "area_m2", "rent_per_m2", "known_amenities"],
            "dataset_size": int(len(valid_df)),
            "excluded_area_outliers": excluded_area_outliers,
            "evaluations": [],
            "selected_k": 0,
            "selected_silhouette": None,
            "segments": [],
        }

    data = build_clustering_data(valid_df)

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
    candidate_ks = [k for k in [3, 4] if k < len(data)]

    for k in candidate_ks:
        model = KMeans(
            n_clusters=k,
            random_state=42,
            n_init=20
        )

        labels = model.fit_predict(X_scaled)
        counts = np.bincount(labels)

        evaluations.append({
            "k": k,
            "silhouette_score": round(
                float(silhouette_score(X_scaled, labels)), 4
            ),
            "min_cluster_size": int(counts.min()),
            "model": model,
            "labels": labels,
        })

    # Ưu tiên k không tạo cụm đơn lẻ bất thường; chọn Silhouette cao nhất
    balanced = [item for item in evaluations if item["min_cluster_size"] >= 5]
    pool = balanced or evaluations
    best = max(
        pool,
        key=lambda item: item["silhouette_score"]
    )

    data["cluster"] = best["labels"]

    raw_profiles = []
    total_valid = len(data) or 1

    for cluster_id, group in data.groupby("cluster"):
        raw_profiles.append({
            "cluster_id": int(cluster_id),
            "listing_count": int(len(group)),
            "share_pct": round(len(group) / total_valid * 100, 1),
            "min_rent": round(float(group["rent_vnd_month"].min()), 0),
            "max_rent": round(float(group["rent_vnd_month"].max()), 0),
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

    # Sắp xếp phân khúc từ giá thấp đến cao và gán nhãn theo đặc trưng thực tế
    raw_profiles.sort(key=lambda item: item["median_rent"])
    max_area_idx = max(range(len(raw_profiles)), key=lambda i: raw_profiles[i]["median_area"]) if raw_profiles else -1
    max_unit_idx = max(range(len(raw_profiles)), key=lambda i: raw_profiles[i]["median_rent_per_m2"]) if raw_profiles else -1

    profiles = []
    for idx, prof in enumerate(raw_profiles):
        if idx == 0:
            label = "Bình dân tiết kiệm"
        elif idx == max_area_idx and prof["median_area"] >= 35:
            label = "Diện tích rộng (Đơn giá/m² thấp)"
        elif idx == max_unit_idx:
            label = "Studio / Nhiều tiện nghi (Đơn giá/m² cao)"
        else:
            label = "Trung cấp phổ biến"
        prof["segment_index"] = idx + 1
        prof["segment_name"] = f"Phân khúc {idx + 1}: {label}"
        profiles.append(prof)

    return {
        "method": "KMeans",
        "features": features,
        "dataset_size": int(len(data)),
        "excluded_area_outliers": excluded_area_outliers,
        "evaluations": [
            {
                "k": item["k"],
                "silhouette_score": item["silhouette_score"],
                "min_cluster_size": item["min_cluster_size"],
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
