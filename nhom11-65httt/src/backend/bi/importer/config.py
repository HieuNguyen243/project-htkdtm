import os
from pathlib import Path
from dotenv import dotenv_values
from ..database_config import CENTRAL_ENV_FILE, load_database_config

BASE_DIR = Path(__file__).resolve().parent.parent

central_env = dotenv_values(CENTRAL_ENV_FILE) if CENTRAL_ENV_FILE.is_file() else {}
BI_ENV = (os.getenv("BI_ENV") or central_env.get("BI_ENV") or "local").lower()

ENV_FILES = {
    "local": ".env",
    "cloud": ".env.cloud",
    "cloud_admin": ".env.cloud.admin",
}

if BI_ENV not in ENV_FILES:
    raise RuntimeError(f"Invalid BI_ENV: {BI_ENV}")

ENV_FILE = BASE_DIR / ENV_FILES[BI_ENV]

IS_CLOUD = BI_ENV in ("cloud", "cloud_admin")
DB_CONFIG = load_database_config(legacy_file=ENV_FILE, cloud=IS_CLOUD)

if BI_ENV == "cloud_admin" and DB_CONFIG["user"].split(".")[0] != "postgres":
    raise RuntimeError("Expected database role: postgres")

SCHEMA_VERSION = "1.0.0-draft.1"
