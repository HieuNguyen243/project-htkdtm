
from pathlib import Path
import json
import os
import sys
import urllib.parse
import urllib.request
import pandas as pd


def _read_bi_env(path):
    values = {}
    if not path.is_file():
        return values
    try:
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            values[k.strip()] = v.strip().strip('"').strip("'")
    except Exception:
        return {}
    return values


class DataRepository:
    """Quản lý dữ liệu thị trường phòng trọ từ nguồn TV1, bản ghi đã lọc hoặc Supabase Cloud TV2."""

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

    def __init__(self, csv_path=None, records=None, source_mode="csv_local"):
        self._data = None
        self.source_mode = source_mode
        if records is not None:
            self.csv_path = Path(csv_path) if csv_path else None
            if source_mode == "csv_local":
                self.source_mode = "records"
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
    def from_records(cls, records, source_mode="records"):
        """Khởi tạo DataRepository trực tiếp từ danh sách dict hoặc DataFrame."""
        return cls(records=records, source_mode=source_mode)

    @classmethod
    def from_supabase(cls, supabase_url=None, supabase_anon_key=None, fallback_csv_path=None):
        """Đọc mart_listings từ Supabase (REST API hoặc PG Reader TV2), tự động fallback CSV nếu chưa cấu hình."""
        project_dir = Path(__file__).resolve().parents[3]
        bi_dir = Path(__file__).resolve().parents[1] / "bi"
        api_env = _read_bi_env(bi_dir / ".env.api")
        reader_env = _read_bi_env(bi_dir / ".env.reader")

        url = (supabase_url if supabase_url is not None else (os.getenv("SUPABASE_URL") or api_env.get("SUPABASE_URL", ""))).rstrip("/")
        key = supabase_anon_key if supabase_anon_key is not None else (os.getenv("SUPABASE_ANON_KEY") or api_env.get("SUPABASE_ANON_KEY", ""))

        # 1. Thử Supabase REST API (/rest/v1/mart_listings)
        if url and key:
            headers = {
                "apikey": key,
                "Authorization": f"Bearer {key}",
                "Accept": "application/json",
            }
            all_rows = []
            offset = 0
            page_size = 1000
            try:
                while True:
                    query = urllib.parse.urlencode({"select": "*", "limit": page_size, "offset": offset})
                    req = urllib.request.Request(f"{url}/rest/v1/mart_listings?{query}", headers=headers)
                    with urllib.request.urlopen(req, timeout=10.0) as resp:
                        if resp.status != 200:
                            all_rows = []
                            break
                        batch = json.loads(resp.read().decode("utf-8"))
                        if not isinstance(batch, list):
                            all_rows = []
                            break
                        all_rows.extend(batch)
                        if len(batch) < page_size:
                            break
                        offset += page_size
                if all_rows:
                    return cls(records=all_rows, source_mode="supabase_rest")
            except Exception:
                pass

        # 2. Thử PostgreSQL Reader (cloud_database.py của TV2) nếu có BI_DB_PASSWORD
        if os.getenv("BI_DB_PASSWORD") or reader_env.get("BI_DB_PASSWORD"):
            try:
                if str(bi_dir) not in sys.path:
                    sys.path.insert(0, str(bi_dir))
                from cloud_database import fetch_mart

                rows = fetch_mart("mart_listings")
                if rows:
                    return cls(records=rows, source_mode="supabase_pg")
            except Exception:
                pass

        # 3. Fallback an toàn về tệp sạch TV1
        return cls(csv_path=fallback_csv_path or (project_dir / "data" / "listings.csv"), source_mode="csv_local")

    @staticmethod
    def _serialize_json_col(series, default_value):
        return [
            value if isinstance(value, str) else json.dumps(value if value is not None else default_value, ensure_ascii=False)
            for value in series
        ]

    def _normalize_dataframe(self, df):
        """Chuẩn hóa kiểu số và các cột JSON khi nhận từ CSV, UI hoặc Supabase JSONB."""
        result = df.copy()
        if result.empty:
            for col in self.REQUIRED_COLUMNS:
                if col not in result.columns:
                    result[col] = pd.Series(dtype="object")
            return result

        # Hỗ trợ cả dict/list JSONB từ Supabase lẫn cột đã parse (amenities/fees/quality_flags)
        json_aliases = [
            ("amenities_json", "amenities", {}),
            ("fees_json", "fees", {}),
            ("quality_flags_json", "quality_flags", []),
        ]
        for json_col, parsed_col, default_val in json_aliases:
            if json_col in result.columns:
                result[json_col] = self._serialize_json_col(result[json_col], default_val)
            elif parsed_col in result.columns:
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
