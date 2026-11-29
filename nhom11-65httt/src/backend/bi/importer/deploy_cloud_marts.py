from pathlib import Path

import psycopg

from importer.config import DB_CONFIG


ROOT = Path(__file__).resolve().parents[3] / "database"


def main():

    mart_files = sorted(
        (ROOT / "data_mart").glob("*.sql")
    )

    if len(mart_files) != 6:
        raise RuntimeError("Expected 6 Data Mart SQL files")

    with psycopg.connect(**DB_CONFIG) as conn:
        with conn.cursor() as cur:
            for path in mart_files:
                cur.execute(
                    path.read_text(encoding="utf-8")
                )
                print("SUCCESS:", path.name)

    api_files = [
        "006_create_api_views.sql",
        "008_extend_api_views.sql",
    ]

    with psycopg.connect(
        **DB_CONFIG, autocommit=True
    ) as conn:
        with conn.cursor() as cur:
            for name in api_files:
                path = ROOT / "supabase" / name

                cur.execute(
                    path.read_text(encoding="utf-8")
                )

                print("SUCCESS:", name)

    print("CLOUD DATA MART DEPLOYMENT SUCCESS")


if __name__ == "__main__":
    main()
