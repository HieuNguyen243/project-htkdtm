
import json
import pandas as pd

from .data_repository import DataRepository


class MarketAnalytics:
    """Phân tích thống kê thị trường phòng trọ."""

    AMENITY_COLUMNS = [
        "air_conditioner",
        "balcony",
        "kitchen",
        "parking",
        "private_bathroom",
        "washer",
        "water_heater",
        "wifi",
    ]

    def __init__(self, repository=None):
        self.repository = repository or DataRepository()

    @staticmethod
    def _safe_round(value, digits=2):
        if pd.isna(value):
            return None
        return round(float(value), digits)

    @staticmethod
    def _safe_json(value):
        if isinstance(value, dict):
            return value
        try:
            result = json.loads(value) if isinstance(value, str) else {}
            return result if isinstance(result, dict) else {}
        except (ValueError, TypeError):
            return {}

    def analyze_overview(self, df):
        """Thống kê tổng quan thị trường."""

        prices = df.loc[
            df["rent_vnd_month"] > 0, "rent_vnd_month"
        ]
        areas = df.loc[df["area_m2"] > 0, "area_m2"]

        return {
            "total_listings": int(len(df)),
            "average_rent": self._safe_round(prices.mean(), 0),
            "median_rent": self._safe_round(prices.median(), 0),
            "min_rent": self._safe_round(prices.min(), 0),
            "max_rent": self._safe_round(prices.max(), 0),
            "average_area": self._safe_round(areas.mean()),
            "median_area": self._safe_round(areas.median()),
            "district_count": int(df["district"].nunique()),
            "room_type_count": int(df["room_type"].nunique()),
        }

    def analyze_by_district(self, df):
        """So sánh thị trường giữa các quận."""

        grouped = df.groupby("district", dropna=False)

        result = []

        for district, group in grouped:
            prices = group.loc[
                group["rent_vnd_month"] > 0,
                "rent_vnd_month"
            ]
            unit_valid = group[
                (group["rent_vnd_month"] > 0) & (group["area_m2"] > 0)
            ]
            unit_prices = (
                unit_valid["rent_vnd_month"] / unit_valid["area_m2"]
            )

            result.append({
                "district": str(district),
                "listing_count": int(len(group)),
                "average_rent": self._safe_round(
                    prices.mean(), 0
                ),
                "median_rent": self._safe_round(
                    prices.median(), 0
                ),
                "average_area": self._safe_round(
                    group.loc[
                        group["area_m2"] > 0, "area_m2"
                    ].mean()
                ),
                "median_rent_per_m2": self._safe_round(
                    unit_prices.median(), 0
                ) if len(unit_prices) else None,
            })

        return sorted(
            result,
            key=lambda x: x["average_rent"] or 0,
            reverse=True
        )

    def analyze_by_room_type(self, df):
        """Thống kê theo loại phòng."""

        result = []

        for room_type, group in df.groupby(
            "room_type", dropna=False
        ):
            prices = group.loc[
                group["rent_vnd_month"] > 0,
                "rent_vnd_month"
            ]

            result.append({
                "room_type": str(room_type),
                "listing_count": int(len(group)),
                "average_rent": self._safe_round(
                    prices.mean(), 0
                ),
                "median_rent": self._safe_round(
                    prices.median(), 0
                ),
            })

        return sorted(
            result,
            key=lambda x: x["listing_count"],
            reverse=True
        )

    def analyze_area_groups(self, df):
        """So sánh giá theo nhóm diện tích."""

        valid = df[
            (df["area_m2"] > 0)
            & (df["rent_vnd_month"] > 0)
        ].copy()

        valid["area_group"] = pd.cut(
            valid["area_m2"],
            bins=[0, 20, 30, 40, 60, float("inf")],
            labels=[
                "Duoi 20m2",
                "20-30m2",
                "30-40m2",
                "40-60m2",
                "Tren 60m2",
            ],
            right=False
        )

        result = []

        for area_group, group in valid.groupby(
            "area_group", observed=True
        ):
            result.append({
                "area_group": str(area_group),
                "listing_count": int(len(group)),
                "average_rent": self._safe_round(
                    group["rent_vnd_month"].mean(), 0
                ),
                "average_rent_per_m2": self._safe_round(
                    (
                        group["rent_vnd_month"]
                        / group["area_m2"]
                    ).mean(),
                    0
                ),
            })

        return result

    def analyze_amenities(self, df):
        """
        Phân tích tiện ích.
        True = có, False = không, None = chưa rõ.
        Tỷ lệ chỉ tính trên các bản ghi đã biết.
        """

        amenity_data = [
            self._safe_json(value)
            for value in df["amenities_json"]
        ]

        result = []

        for amenity in self.AMENITY_COLUMNS:
            values = [
                item.get(amenity)
                for item in amenity_data
            ]

            known = [
                value for value in values
                if value is True or value is False
            ]

            yes_count = sum(value is True for value in known)

            result.append({
                "amenity": amenity,
                "known_count": int(len(known)),
                "unknown_count": int(len(values) - len(known)),
                "yes_count": int(yes_count),
                "yes_rate": self._safe_round(
                    yes_count / len(known) * 100
                    if known else None
                ),
            })

        return sorted(
            result,
            key=lambda x: x["yes_rate"] or 0,
            reverse=True
        )

    def analyze_price_per_m2(self, df):
        """Thống kê giá thuê trên mỗi mét vuông."""

        valid = df[
            (df["rent_vnd_month"] > 0)
            & (df["area_m2"] > 0)
        ].copy()

        valid["rent_per_m2"] = (
            valid["rent_vnd_month"] / valid["area_m2"]
        )

        return {
            "valid_listing_count": int(len(valid)),
            "average_rent_per_m2": self._safe_round(
                valid["rent_per_m2"].mean(), 0
            ),
            "median_rent_per_m2": self._safe_round(
                valid["rent_per_m2"].median(), 0
            ),
        }

    def run_market_analytics(self):
        """Chạy toàn bộ phân tích thị trường."""

        df = self.repository.get_room_listings()

        df["rent_vnd_month"] = pd.to_numeric(
            df["rent_vnd_month"], errors="coerce"
        )
        df["area_m2"] = pd.to_numeric(
            df["area_m2"], errors="coerce"
        )

        return {
            "overview": self.analyze_overview(df),
            "by_district": self.analyze_by_district(df),
            "by_room_type": self.analyze_by_room_type(df),
            "by_area": self.analyze_area_groups(df),
            "amenities": self.analyze_amenities(df),
            "price_per_m2": self.analyze_price_per_m2(df),
        }


def run_market_analytics(repository=None):
    """API thuận tiện cho TV4 tích hợp."""

    return MarketAnalytics(repository=repository).run_market_analytics()


if __name__ == "__main__":
    import pprint
    pprint.pp(run_market_analytics())
