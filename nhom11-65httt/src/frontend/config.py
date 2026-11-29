"""Shared configuration for the TV4 Streamlit rental analysis frontend."""

from __future__ import annotations

import csv
import os
from pathlib import Path

FRONTEND_DIR = Path(__file__).resolve().parent
FIXTURES_DIR = FRONTEND_DIR / "fixtures"
PROJECT_DATA_DIR = FRONTEND_DIR.parents[1] / "data"
REFERENCE_DATA_DIR = PROJECT_DATA_DIR / "reference"

SUPPORTED_UI_VERSION = "2.0.0-portal-bi-ai"
DEFAULT_SAMPLE_LISTINGS_PATH = FIXTURES_DIR / "sample_listings.csv"
DEFAULT_SAMPLE_RESULTS_PATH = FIXTURES_DIR / "sample_results.json"
DEFAULT_REAL_LISTINGS_PATH = PROJECT_DATA_DIR / "listings.csv"
DEFAULT_REAL_MANIFEST_PATH = PROJECT_DATA_DIR / "manifest.json"

PROVIDER_MODE_LOCAL = "local"
PROVIDER_MODE_SUPABASE = "supabase"
PROVIDER_MODE_MOCK = "mock"
PROVIDER_MODE_REAL = "real"

# Apache Superset BI connection (TV2 defaults to localhost:8089)
DEFAULT_SUPERSET_URL = os.environ.get("SUPERSET_URL", "http://localhost:8089")

# Supabase Data Mart configuration (TV2 credentials)
DEFAULT_SUPABASE_URL = os.environ.get("SUPABASE_URL", "")
DEFAULT_SUPABASE_ANON_KEY = os.environ.get("SUPABASE_ANON_KEY", "")

# Gemini API configuration for AI Chatbot (TV3 module)
DEFAULT_GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")

SUPERSET_DASHBOARDS: tuple[dict[str, str], ...] = (
    {
        "slug": "phongtro-market",
        "title": "Phân tích thị trường giá thuê",
        "description": "Phân tích giá thuê trung vị, phân bố giá theo quận, đơn giá/m² và cơ cấu nguồn cung.",
        "accent": "#b65b91",
        "kpi_summary": "10 biểu đồ: Giá trung vị, P25/P75, giá/m² theo quận, phân bố khoảng giá và bảng chi tiết.",
    },
    {
        "slug": "phongtro-affordability",
        "title": "Phân tích khả năng chi trả",
        "description": "Độ bao phủ ngân sách sinh viên (mức 2-3-4-5 triệu), tương quan tiền cọc và chi phí sinh hoạt.",
        "accent": "#348477",
        "kpi_summary": "10 biểu đồ: Tỷ lệ phù hợp ngân sách 3M, độ phủ giá, thiếu giá, so sánh các mức ngân sách.",
    },
    {
        "slug": "phongtro-quality",
        "title": "Phân tích chất lượng dữ liệu",
        "description": "Theo dõi tỷ lệ thiếu giá, thiếu phí, thiếu tọa độ, cờ nghi trùng và chất lượng các đợt nhập batch.",
        "accent": "#8062b4",
        "kpi_summary": "10 biểu đồ: Tỷ lệ thiếu dữ liệu theo trường, chất lượng tọa độ, độ mới theo nguồn và nhật ký batch.",
    },
)

DISTRICTS: tuple[str, ...] = ("Thanh Xuân", "Đống Đa", "Cầu Giấy")

CAMPUSES: tuple[dict[str, object], ...] = (
    {
        "campus_id": "tlu_hanoi",
        "school_name": "Trường Đại học Thủy lợi",
        "campus_name": "Cơ sở chính Hà Nội",
        "address_text": "175 Tây Sơn, phường Kim Liên, Hà Nội",
        "district": "Đống Đa",
    },
    {
        "campus_id": "utc_hanoi",
        "school_name": "Trường Đại học Giao thông Vận tải",
        "campus_name": "Cơ sở Hà Nội",
        "address_text": "Số 3 Cầu Giấy, phường Láng, Hà Nội",
        "district": "Cầu Giấy",
    },
)

# Fallback room types
DEFAULT_ROOM_TYPES: dict[str, str] = {
    "room": "Phòng trọ",
    "self_contained": "Phòng khép kín",
    "studio_mini": "Studio mini",
    "loft_room": "Phòng có gác",
    "shared_place": "Chỗ ở ghép",
}


def load_room_types_catalog() -> dict[str, str]:
    """Dynamically load room types from reference/room_types.csv with fallback."""
    catalog_path = REFERENCE_DATA_DIR / "room_types.csv"
    if not catalog_path.exists():
        return dict(DEFAULT_ROOM_TYPES)
    try:
        loaded: dict[str, str] = {}
        with catalog_path.open("r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for row in reader:
                code = (row.get("room_type_code") or "").strip()
                label = (row.get("label_vi") or "").strip()
                in_scope = (row.get("include_in_scope") or "").strip().lower()
                if code and label and in_scope in {"true", "1"}:
                    loaded[code] = label
        return loaded or dict(DEFAULT_ROOM_TYPES)
    except Exception:
        return dict(DEFAULT_ROOM_TYPES)


ROOM_TYPES: dict[str, str] = load_room_types_catalog()

# Fallback amenities
DEFAULT_AMENITIES: dict[str, str] = {
    "air_conditioner": "Điều hòa",
    "parking": "Chỗ để xe",
    "private_bathroom": "Vệ sinh riêng",
    "wifi": "Internet/Wi-Fi",
    "washer": "Máy giặt",
    "balcony": "Ban công",
    "water_heater": "Bình nóng lạnh",
    "kitchen": "Khu bếp",
}


def load_amenity_catalog() -> dict[str, str]:
    """Dynamically load amenity catalog from reference/amenity_catalog.csv with fallback."""
    catalog_path = REFERENCE_DATA_DIR / "amenity_catalog.csv"
    if not catalog_path.exists():
        return dict(DEFAULT_AMENITIES)
    try:
        loaded: dict[str, str] = {}
        with catalog_path.open("r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for row in reader:
                code = (row.get("amenity_code") or "").strip()
                label = (row.get("label_vi") or "").strip()
                if code and label:
                    loaded[code] = label
        return loaded or dict(DEFAULT_AMENITIES)
    except Exception:
        return dict(DEFAULT_AMENITIES)


AMENITIES: dict[str, str] = load_amenity_catalog()

PRICE_BASIS_LABELS: dict[str, str] = {
    "room": "Theo phòng (VNĐ/tháng)",
    "person": "Theo người (VNĐ/người/tháng)",
}

DATA_SOURCES: tuple[str, ...] = ("phongtro123", "muaban", "mixstay")

MAX_COMPARE_ITEMS = 4
MIN_COMPARE_ITEMS = 2

# Schema standard 36 columns for clean TV1 listings
REQUIRED_LISTING_COLUMNS: tuple[str, ...] = (
    "listing_id",
    "source_name",
    "source_record_key",
    "public_code",
    "source_url",
    "raw_ref",
    "run_id",
    "content_hash",
    "collected_at",
    "posted_at",
    "posted_date",
    "expires_on",
    "title",
    "description_clean",
    "room_type",
    "area_m2",
    "rent_vnd_month",
    "price_basis",
    "deposit_vnd",
    "deposit_months",
    "fees_json",
    "amenities_json",
    "district",
    "ward",
    "address_clean",
    "latitude",
    "longitude",
    "geo_confidence",
    "max_occupants",
    "available_rooms",
    "duplicate_group_id",
    "duplicate_status",
    "is_representative",
    "listing_status",
    "record_status",
    "quality_flags_json",
)

