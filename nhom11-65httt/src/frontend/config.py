"""Shared configuration for the TV4 Streamlit rental analysis frontend."""

from __future__ import annotations

import csv
import os
import sys
from pathlib import Path
from dotenv import dotenv_values

FRONTEND_DIR = Path(__file__).resolve().parent
BACKEND_DIR = FRONTEND_DIR.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from bi.superset.dashboard_contract import DASHBOARD_SLUG, DASHBOARD_TITLE, DASHBOARD_DESCRIPTION

PROJECT_DATA_DIR = FRONTEND_DIR.parents[1] / "data"
REFERENCE_DATA_DIR = PROJECT_DATA_DIR / "reference"


def service_setting(name: str, default: str = "") -> str:
    value = os.environ.get(name)
    if value is not None:
        return value
    env_path = FRONTEND_DIR.parent / ".env"
    values = dotenv_values(env_path) if env_path.is_file() else {}
    return values.get(name) or default


def portal_data_source() -> str:
    mode = service_setting("PORTAL_DATA_SOURCE", "database").strip().lower()
    if mode not in {"database", "csv"}:
        raise ValueError("PORTAL_DATA_SOURCE phải là database hoặc csv.")
    return mode

# Apache Superset BI connection (TV2 defaults to localhost:8089)
DEFAULT_SUPERSET_URL = service_setting("SUPERSET_URL", "http://localhost:8089")

# Gemini API configuration for AI Chatbot (TV3 module)
DEFAULT_GEMINI_API_KEY = service_setting("GEMINI_API_KEY", "")
DEFAULT_GEMINI_MODEL = service_setting("GEMINI_MODEL", "gemini-3.5-flash-lite")

SUPERSET_DASHBOARD = {
    "slug": DASHBOARD_SLUG,
    "title": DASHBOARD_TITLE,
    "description": DASHBOARD_DESCRIPTION,
}

DISTRICTS: tuple[str, ...] = ("Thanh Xuân", "Đống Đa", "Cầu Giấy")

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
    if portal_data_source() == "database":
        return dict(DEFAULT_ROOM_TYPES)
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
    if portal_data_source() == "database":
        return dict(DEFAULT_AMENITIES)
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
