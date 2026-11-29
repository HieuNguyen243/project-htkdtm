
from pathlib import Path
import json
import pandas as pd


class DataRepository:
    """Quản lý dữ liệu thị trường phòng trọ từ nguồn TV1 hoặc bản ghi đã lọc."""

    REQUIRED_COLUMNS = {
        "listing_id",
        "title",
        "description_clean",
        "room_type",
        "area_m2",
        "rent_vnd_month",
        "price_basis",
        "amenities_json",
        "district",
        "ward",
        "geo_confidence",
        "duplicate_status",
        "quality_flags_json",
    }

    def __init__(self, csv_path=None, records=None):
        self._data = None
        if records is not None:
            self.csv_path = Path(csv_path) if csv_path else None
            self._data = self._normalize_dataframe(
                records.copy() if isinstance(records, pd.DataFrame) else pd.DataFrame(records)
            )
            return

        project_dir = Path(__file__).resolve().parents[3]
        self.csv_path = (
            Path(csv_path)
            if csv_path
            else project_dir / "data" / "listings.csv"
        )

        if not self.csv_path.exists():
            raise FileNotFoundError(
                f"Khong tim thay du lieu TV1: {self.csv_path}"
            )

    @classmethod
    def from_records(cls, records):
        """Khởi tạo DataRepository trực tiếp từ danh sách dict hoặc DataFrame."""
        return cls(records=records)

    @staticmethod
    def _serialize_json_col(series, default_value):
        return [
            value if isinstance(value, str) else json.dumps(value if value is not None else default_value, ensure_ascii=False)
            for value in series
        ]

    def _normalize_dataframe(self, df):
        """Chuẩn hóa kiểu số và các cột JSON khi nhận từ CSV hoặc dict đã parse."""
        result = df.copy()
        if result.empty:
            for col in self.REQUIRED_COLUMNS:
                if col not in result.columns:
                    result[col] = pd.Series(dtype="object")
            return result

        # Hỗ trợ dữ liệu đã parse từ frontend provider (amenities/fees/quality_flags)
        json_aliases = [
            ("amenities_json", "amenities", {}),
            ("fees_json", "fees", {}),
            ("quality_flags_json", "quality_flags", []),
        ]
        for json_col, parsed_col, default_val in json_aliases:
            if json_col not in result.columns and parsed_col in result.columns:
                result[json_col] = self._serialize_json_col(result[parsed_col], default_val)

        if "duplicate_status" not in result.columns:
            result["duplicate_status"] = "unique"

        missing = self.REQUIRED_COLUMNS - set(result.columns)
        if missing:
            raise ValueError(
                f"Thieu cot du lieu bat buoc: {sorted(missing)}"
            )

        result["rent_vnd_month"] = pd.to_numeric(
            result["rent_vnd_month"], errors="coerce"
        )
        result["area_m2"] = pd.to_numeric(
            result["area_m2"], errors="coerce"
        )
        return result

    def load_listings(self):
        """Đọc toàn bộ dữ liệu, không chỉnh sửa file CSV gốc."""

        if self._data is None:
            df = pd.read_csv(
                self.csv_path,
                encoding="utf-8-sig",
                low_memory=False
            )
            self._data = self._normalize_dataframe(df)

        return self._data.copy()

    def get_room_listings(self):
        """Chỉ lấy tin có giá thuê theo phòng."""

        df = self.load_listings()

        return df[
            df["price_basis"].astype(str).str.strip().str.lower()
            == "room"
        ].copy()

    def get_person_listings(self):
        """Tách riêng tin có giá thuê theo người."""

        df = self.load_listings()

        return df[
            df["price_basis"].astype(str).str.strip().str.lower()
            == "person"
        ].copy()

    def get_ml_price_data(self):
        """Lấy dữ liệu hợp lệ cho mô hình dự đoán giá."""

        df = self.get_room_listings()

        return df[
            (df["rent_vnd_month"] > 0)
            & (df["area_m2"] > 0)
        ].copy()

    def get_market_summary(self):
        """Tạo các chỉ số tổng quan thị trường."""

        df = self.get_room_listings()
        valid_price = df[df["rent_vnd_month"] > 0]
        valid_area = df[df["area_m2"] > 0]

        return {
            "total_listings": len(df),
            "valid_price_count": len(valid_price),
            "valid_area_count": len(valid_area),
            "district_count": df["district"].nunique(),
            "room_type_count": df["room_type"].nunique(),
            "average_rent": round(
                valid_price["rent_vnd_month"].mean(), 0
            ),
            "median_rent": round(
                valid_price["rent_vnd_month"].median(), 0
            ),
            "min_rent": valid_price["rent_vnd_month"].min(),
            "max_rent": valid_price["rent_vnd_month"].max(),
            "median_area": valid_area["area_m2"].median(),
        }

    def get_data_quality_report(self):
        """Kiểm tra dữ liệu thiếu và chất lượng dữ liệu."""

        df = self.get_room_listings()

        columns = [
            "rent_vnd_month",
            "area_m2",
            "district",
            "ward",
            "room_type",
            "amenities_json",
            "geo_confidence",
        ]

        return {
            "total_room_listings": len(df),
            "missing_values": {
                col: int(df[col].isna().sum())
                for col in columns
            },
            "invalid_area_count": int(
                (df["area_m2"] <= 0).sum()
            ),
            "invalid_price_count": int(
                (df["rent_vnd_month"] <= 0).sum()
            ),
            "duplicate_status": (
                df["duplicate_status"]
                .value_counts(dropna=False)
                .to_dict()
            ),
            "geo_confidence": (
                df["geo_confidence"]
                .value_counts(dropna=False)
                .to_dict()
            ),
        }
