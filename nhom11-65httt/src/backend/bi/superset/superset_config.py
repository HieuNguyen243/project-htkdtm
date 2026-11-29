import os
from urllib.parse import quote_plus

SECRET_KEY = os.environ["SUPERSET_SECRET_KEY"]

DB_PASSWORD = quote_plus(
    os.environ["SUPERSET_DB_PASSWORD"]
)

SQLALCHEMY_DATABASE_URI = (
    "postgresql+psycopg2://"
    f"superset:{DB_PASSWORD}"
    "@superset_meta:5432/superset"
)

ROW_LIMIT = 10000

SQLLAB_TIMEOUT = 120

SUPERSET_WEBSERVER_TIMEOUT = 120

WTF_CSRF_ENABLED = True

FEATURE_FLAGS = {
    "EMBEDDED_SUPERSET": True,
}

LANGUAGES = {
    "en": {
        "flag": "us",
        "name": "English",
    },
}

BABEL_DEFAULT_LOCALE = "en"

# Allow dashboard embedding from local Streamlit
from copy import deepcopy
from superset.config import TALISMAN_CONFIG as DEFAULT_TALISMAN_CONFIG

TALISMAN_ENABLED = True

TALISMAN_CONFIG = deepcopy(DEFAULT_TALISMAN_CONFIG)

TALISMAN_CONFIG["frame_options"] = None

TALISMAN_CONFIG["content_security_policy"]["frame-ancestors"] = [
    "'self'",
    "http://localhost:8501",
    "http://127.0.0.1:8501",
]

TALISMAN_CONFIG["force_https"] = False

SESSION_COOKIE_SAMESITE = "Lax"

