
import json
import numpy as np
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from .data_repository import DataRepository


AMENITIES = [
    "air_conditioner",
    "balcony",
    "kitchen",
    "parking",
    "private_bathroom",
    "washer",
    "water_heater",
    "wifi",
]


def _parse_amenities_entry(value):
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            data = json.loads(value)
            return data if isinstance(data, dict) else {}
        except (ValueError, TypeError):
            return {}
    return {}


def prepare_features(df):
    """Tạo đặc trưng từ dữ liệu TV1 hoặc dict đầu vào cho dự báo giá."""

    result = df.copy()

    result["area_m2"] = (
        pd.to_numeric(result["area_m2"], errors="coerce")
        if "area_m2" in result.columns
        else np.nan
    )

    for col in ("district", "ward", "room_type"):
        if col in result.columns:
            result[col] = result[col].fillna("Unknown").replace("", "Unknown")
        else:
            result[col] = "Unknown"

    if "amenities_json" in result.columns:
        raw_amenities = result["amenities_json"].tolist()
    elif "amenities" in result.columns:
        raw_amenities = result["amenities"].tolist()
    else:
        raw_amenities = [{} for _ in range(len(result))]

    amenity_data = [_parse_amenities_entry(value) for value in raw_amenities]

    for amenity in AMENITIES:
        values = [item.get(amenity) for item in amenity_data]

        # True = 1, False = 0, None = giá trị chưa biết.
        result[amenity] = [
            float(value) if value is True or value is False else np.nan
            for value in values
        ]

        # Bổ sung thông tin tiện ích đã được khai báo hay chưa.
        result[amenity + "_known"] = [
            int(value is True or value is False)
            for value in values
        ]

    return result


class PriceModel:
    """Mô hình dự đoán giá thuê phòng trọ."""

    NUMERIC_FEATURES = ["area_m2"] + AMENITIES + [
        amenity + "_known" for amenity in AMENITIES
    ]

    CATEGORICAL_FEATURES = [
        "district",
        "ward",
        "room_type",
    ]

    def __init__(self):
        numeric_pipeline = Pipeline([
            ("imputer", SimpleImputer(strategy="median"))
        ])

        categorical_pipeline = Pipeline([
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("encoder", OneHotEncoder(handle_unknown="ignore")),
        ])

        preprocessor = ColumnTransformer([
            ("numeric", numeric_pipeline, self.NUMERIC_FEATURES),
            ("categorical", categorical_pipeline,
             self.CATEGORICAL_FEATURES),
        ])

        self.pipeline = Pipeline([
            ("preprocessor", preprocessor),
            ("model", RandomForestRegressor(
                n_estimators=300,
                max_depth=12,
                min_samples_leaf=2,
                random_state=42,
                n_jobs=-1,
            )),
        ])

        self.train_data = None
        self.is_trained = False

    def _baseline_predict(self, X_train, y_train, X_test):
        """Baseline: trung vị theo quận và loại phòng."""

        train = X_train.copy()
        train["target"] = y_train.values

        group_medians = train.groupby(
            ["district", "room_type"]
        )["target"].median()

        district_medians = train.groupby(
            "district"
        )["target"].median()

        global_median = float(y_train.median())

        predictions = []

        for _, row in X_test.iterrows():
            key = (row["district"], row["room_type"])

            if key in group_medians.index:
                value = group_medians.loc[key]
            elif row["district"] in district_medians.index:
                value = district_medians.loc[row["district"]]
            else:
                value = global_median

            predictions.append(float(value))

        return np.array(predictions)

    def train_and_evaluate(self, repository=None):
        repository = repository or DataRepository()
        df = repository.get_ml_price_data()

        if len(df) < 10:
            raise ValueError(
                f"Khong du du lieu theo phong de huan luyen (co {len(df)} tin)."
            )

        df = prepare_features(df)

        X = df[
            self.NUMERIC_FEATURES + self.CATEGORICAL_FEATURES
        ].copy()

        y = df["rent_vnd_month"].astype(float)

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42
        )

        self.pipeline.fit(X_train, y_train)

        predictions = self.pipeline.predict(X_test)
        baseline = self._baseline_predict(
            X_train, y_train, X_test
        )

        def metrics(actual, predicted):
            return {
                "MAE": round(float(
                    mean_absolute_error(actual, predicted)
                ), 2),
                "RMSE": round(float(
                    np.sqrt(mean_squared_error(actual, predicted))
                ), 2),
                "R2": round(float(
                    r2_score(actual, predicted)
                ), 4),
            }

        self.train_data = X_train
        self.is_trained = True

        importance = permutation_importance(
            self.pipeline,
            X_test,
            y_test,
            n_repeats=5,
            random_state=42,
            scoring="neg_mean_absolute_error",
            n_jobs=-1,
        )

        feature_importance = sorted(
            [
                {
                    "feature": feature,
                    "importance": round(float(score), 4),
                }
                for feature, score in zip(
                    X.columns, importance.importances_mean
                )
            ],
            key=lambda item: item["importance"],
            reverse=True,
        )

        return {
            "model": "RandomForestRegressor",
            "dataset_size": int(len(df)),
            "train_size": int(len(X_train)),
            "test_size": int(len(X_test)),
            "random_state": 42,
            "random_forest": metrics(y_test, predictions),
            "baseline": metrics(y_test, baseline),
            "feature_importance": feature_importance,
        }

    def estimate_fair_price(self, features):
        """Ước tính giá thuê cho một căn phòng."""

        if not self.is_trained:
            self.train_and_evaluate()

        row = pd.DataFrame([features])
        row = prepare_features(row)

        X = row[
            self.NUMERIC_FEATURES + self.CATEGORICAL_FEATURES
        ]

        prediction = float(self.pipeline.predict(X)[0])

        return {
            "estimated_rent_vnd_month": round(prediction, 0),
            "model": "RandomForestRegressor",
        }


def run_price_model(repository=None):
    return PriceModel().train_and_evaluate(repository=repository)


def estimate_fair_price(features, model=None, repository=None):
    """Hàm mức module ước lượng giá thuê tham chiếu phục vụ tích hợp TV4."""
    active_model = model or PriceModel()
    if not active_model.is_trained:
        active_model.train_and_evaluate(repository=repository)
    return active_model.estimate_fair_price(features)


if __name__ == "__main__":
    import pprint
    pprint.pp(run_price_model())
