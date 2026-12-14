"""Shared PostgreSQL configuration, primarily from src/.env."""
import os
from pathlib import Path

from dotenv import dotenv_values

CENTRAL_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"
DATABASE_KEYS = ("HOST", "PORT", "NAME", "USER", "PASSWORD", "SSLMODE")


def load_database_config(*, legacy_file=None, cloud=True, env_file=None, environ=None):
    """Prefer environment > central .env > legacy file; accept old BI_DB_* names."""
    values = {}
    sources = []
    if legacy_file is not None and Path(legacy_file).is_file():
        sources.append(dotenv_values(legacy_file))
    central = Path(env_file) if env_file is not None else CENTRAL_ENV_FILE
    if central.is_file():
        sources.append(dotenv_values(central))
    sources.append(os.environ if environ is None else environ)
    for source in sources:
        for suffix in DATABASE_KEYS:
            for prefix in ("BI_DB_", "DB_"):
                key = prefix + suffix
                if key in source:
                    values["DB_" + suffix] = source[key]
    missing = ["DB_" + suffix for suffix in DATABASE_KEYS[:-1] if not values.get("DB_" + suffix)]
    if missing:
        raise RuntimeError(f"Missing database configuration in src/.env: {', '.join(missing)}")
    config = {
        "host": values["DB_HOST"],
        "port": int(values["DB_PORT"]),
        "dbname": values["DB_NAME"],
        "user": values["DB_USER"],
        "password": values["DB_PASSWORD"],
        "sslmode": "require" if cloud else values.get("DB_SSLMODE") or "prefer",
        "connect_timeout": 10,
    }
    if cloud and config["host"] in ("localhost", "127.0.0.1", "::1"):
        raise RuntimeError("Cloud mode cannot use localhost")
    if cloud and config["dbname"] != "postgres":
        raise RuntimeError("Invalid Supabase database name")
    return config
