
import json
import numpy as np
import pandas as pd

from sklearn.model_selection import KFold, cross_val_predict

from .data_repository import DataRepository
from .price_model import PriceModel, prepare_features


def detect_price_anomalies():
    """Phát hiện tin có giá thấp/cao hơn giá mô hình dự đoán."""

    df = DataRepository().get_ml_price_data().reset_index(drop=True)
    prepared = prepare_features(df)

    model = PriceModel()

    features = (
        model.NUMERIC_FEATURES + model.CATEGORICAL_FEATURES
    )
    X = prepared[features]
    y = prepared["rent_vnd_month"].astype(float)

    cv = KFold(n_splits=5, shuffle=True, random_state=42)

    predictions = cross_val_predict(
        model.pipeline, X, y, cv=cv, n_jobs=1
    )

    result = df[
        ["listing_id", "title", "district", "room_type",
         "area_m2", "rent_vnd_month", "duplicate_status"]
    ].copy()

    result["predicted_rent"] = predictions
    result["deviation_rate"] = (
        result["rent_vnd_month"] - result["predicted_rent"]
    ) / result["predicted_rent"]

    def classify(rate):
        if rate <= -0.20:
            return "potential_bargain"
        if rate >= 0.25:
            return "potential_overpriced"
        return "normal"

    result["anomaly_type"] = result["deviation_rate"].apply(classify)

    def quality_warning(row):
        warnings = []

        if row["duplicate_status"] != "unique":
            warnings.append("duplicate_status_" + str(row["duplicate_status"]))

        return warnings

    result["quality_warnings"] = result.apply(
        quality_warning, axis=1
    )

    anomalies = result[
        result["anomaly_type"] != "normal"
    ].copy()

    anomalies = anomalies.sort_values(
        "deviation_rate"
    )

    return {
        "method": "5-fold out-of-fold prediction residuals",
        "total_evaluated": int(len(result)),
        "bargain_count": int(
            (result["anomaly_type"] == "potential_bargain").sum()
        ),
        "overpriced_count": int(
            (result["anomaly_type"] == "potential_overpriced").sum()
        ),
        "thresholds": {
            "potential_bargain": -0.20,
            "potential_overpriced": 0.25,
        },
        "anomalies": anomalies.replace(
            {np.nan: None}
        ).to_dict(orient="records"),
    }


if __name__ == "__main__":
    import pprint
    pprint.pp(detect_price_anomalies())
