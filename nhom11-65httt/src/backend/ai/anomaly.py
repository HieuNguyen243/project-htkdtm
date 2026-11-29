
import json
import numpy as np
import pandas as pd

from sklearn.model_selection import KFold, cross_val_predict

from .data_repository import DataRepository
from .price_model import PriceModel, prepare_features


def _parse_flags(value):
    if isinstance(value, list):
        return [str(v) for v in value]
    if isinstance(value, str) and value.strip():
        try:
            parsed = json.loads(value)
            if isinstance(parsed, list):
                return [str(v) for v in parsed]
        except (ValueError, TypeError):
            return []
    return []


def _has_known_fee(fees_value):
    if isinstance(fees_value, str) and fees_value.strip():
        try:
            fees_value = json.loads(fees_value)
        except (ValueError, TypeError):
            fees_value = {}
    if not isinstance(fees_value, dict):
        return False
    for entry in fees_value.values():
        if isinstance(entry, dict) and entry.get("status") in {"known", "free", "included"}:
            return True
    return False


def detect_price_anomalies(repository=None):
    """Phát hiện tin có giá thấp/cao hơn giá mô hình dự đoán."""

    repository = repository or DataRepository()
    df = repository.get_ml_price_data().reset_index(drop=True)
    if len(df) < 10:
        return {
            "method": "5-fold out-of-fold prediction residuals",
            "total_evaluated": int(len(df)),
            "bargain_count": 0,
            "overpriced_count": 0,
            "thresholds": {"potential_bargain": -0.20, "potential_overpriced": 0.25},
            "anomalies": [],
        }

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

    cols = [
        c for c in [
            "listing_id", "title", "district", "ward", "room_type",
            "area_m2", "rent_vnd_month", "duplicate_status",
            "quality_flags_json", "fees_json", "source_name",
        ] if c in df.columns
    ]
    result = df[cols].copy()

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
    result["quality_flags"] = result["quality_flags_json"].apply(_parse_flags) if "quality_flags_json" in result.columns else [[] for _ in range(len(result))]

    def quality_warning(row):
        warnings = []
        if row.get("duplicate_status") != "unique":
            warnings.append("duplicate_status_" + str(row.get("duplicate_status")))
        for flag in row.get("quality_flags", []):
            if flag in {"POSSIBLE_DUPLICATE", "MISSING_POSTED_AT", "GEO_AREA_ONLY", "CONTACT_REDACTED", "DISTRICT_UNCONFIRMED"}:
                warnings.append(flag)
        if "fees_json" in result.columns and not _has_known_fee(row.get("fees_json")):
            warnings.append("MISSING_FEE_INFO")
        return list(dict.fromkeys(warnings))

    result["quality_warnings"] = result.apply(
        quality_warning, axis=1
    )

    drop_cols = [c for c in ("quality_flags_json", "fees_json") if c in result.columns]
    if drop_cols:
        result = result.drop(columns=drop_cols)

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
