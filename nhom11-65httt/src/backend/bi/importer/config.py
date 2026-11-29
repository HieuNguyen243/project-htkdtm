import os
from pathlib import Path
from dotenv import dotenv_values

BASE_DIR = Path(__file__).resolve().parent.parent

BI_ENV = os.getenv("BI_ENV", "local").lower()

ENV_FILES = {
    "local": ".env",
    "cloud": ".env.cloud",
    "cloud_admin": ".env.cloud.admin",
}

if BI_ENV not in ENV_FILES:
    raise RuntimeError(f"Invalid BI_ENV: {BI_ENV}")

ENV_FILE = BASE_DIR / ENV_FILES[BI_ENV]

if not ENV_FILE.exists():
    raise RuntimeError(f"Missing {ENV_FILE.name}")

env = dotenv_values(ENV_FILE)

required = [
    "DB_HOST",
    "DB_PORT",
    "DB_NAME",
    "DB_USER",
    "DB_PASSWORD",
]

for key in required:
    if not env.get(key):
        raise RuntimeError(
            f"Missing {key} in {ENV_FILE.name}"
        )

IS_CLOUD = BI_ENV in ("cloud", "cloud_admin")

DB_CONFIG = {
    "host": env["DB_HOST"],
    "port": int(env["DB_PORT"]),
    "dbname": env["DB_NAME"],
    "user": env["DB_USER"],
    "password": env["DB_PASSWORD"],
    "sslmode": (
        "require" if IS_CLOUD
        else env.get("DB_SSLMODE", "prefer")
    ),
    "connect_timeout": 10,
}

if IS_CLOUD:
    if DB_CONFIG["host"] in (
        "localhost", "127.0.0.1", "::1"
    ):
        raise RuntimeError(
            "Cloud mode cannot use localhost"
        )

    if DB_CONFIG["dbname"] != "postgres":
        raise RuntimeError(
            "Invalid Supabase database name"
        )

    expected_role = (
        "postgres" if BI_ENV == "cloud_admin"
        else "bi_importer"
    )

    actual_role = DB_CONFIG["user"].split(".")[0]

    if actual_role != expected_role:
        raise RuntimeError(
            f"Expected database role: {expected_role}"
        )

SCHEMA_VERSION = "1.0.0-draft.1"