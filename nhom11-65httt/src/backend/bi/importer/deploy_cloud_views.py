from pathlib import Path

from .config import BI_ENV
from .connection import get_connection

BASE_DIR = Path(__file__).resolve().parents[3]
VIEWS_DIR = BASE_DIR / "database" / "views"

VIEW_FILES = [
    "vw_listing_current.sql",
    "vw_listing_by_batch.sql",
    "vw_market_price.sql",
    "vw_affordability.sql",
    "vw_listing_quality.sql",
    "vw_import_batch_quality.sql",
    "vw_batch_market_price.sql",
    "vw_batch_affordability.sql",
    "vw_batch_listing_quality.sql",
]


def main():

    if BI_ENV != "cloud_admin":
        raise RuntimeError("Cloud admin mode required")

    for filename in VIEW_FILES:
        if not (VIEWS_DIR / filename).is_file():
            raise FileNotFoundError(filename)

    with get_connection() as conn:
        with conn.cursor() as cur:

            for filename in VIEW_FILES:

                path = VIEWS_DIR / filename
                sql = path.read_text(encoding="utf-8")

                cur.execute(sql)

                print(f"EXECUTED: {filename}")

    print("\nCLOUD VIEWS DEPLOYMENT SUCCESS")


if __name__ == "__main__":
    main()
