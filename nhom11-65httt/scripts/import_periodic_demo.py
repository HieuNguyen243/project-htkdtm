"""Deploy only the labelled simulation into demo.periodic_observation (PostgreSQL)."""
import argparse
import json
import os
from pathlib import Path
import sys

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "src/backend"))
from ai.periodic_data import DEFAULT_ROOT, load_demo, period_rows


def import_demo(connection, dataset):
    ddl = (PROJECT / "src/database/demo/periodic_demo.sql").read_text(encoding="utf-8")
    rows = []
    manifest = dataset["manifest"]
    for period in manifest["periods"]:
        for row in period_rows(dataset, period["id"]):
            if row.get("data_origin") != "synthetic":
                raise ValueError("Refusing a non-synthetic record")
            rows.append((manifest["scenario_id"], period["id"], period["kind"], row["snapshot_at"],
                         "[MÔ PHỎNG] " + period["label"], period["partial"], row["listing_id"], json.dumps(row, ensure_ascii=False)))
    with connection:
        with connection.cursor() as cursor:
            cursor.execute(ddl)
            cursor.executemany("""INSERT INTO demo.periodic_observation
                (scenario_id,period_id,period_kind,snapshot_at,period_label,is_partial,listing_id,record_json)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s::jsonb)
                ON CONFLICT (scenario_id,period_id,listing_id) DO UPDATE SET
                record_json=EXCLUDED.record_json, period_label=EXCLUDED.period_label, is_partial=EXCLUDED.is_partial""", rows)
    return len(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_ROOT)
    args = parser.parse_args()
    url = os.getenv("BI_DEMO_DATABASE_URL")
    if not url:
        parser.error("Set BI_DEMO_DATABASE_URL in the server environment; no URL/password is accepted on the command line.")
    import psycopg
    dataset = load_demo(args.data_dir)
    connection = psycopg.connect(url, connect_timeout=10)
    try:
        count = import_demo(connection, dataset)
    finally:
        connection.close()
    print(f"Imported {count} synthetic period observations. Real tables unchanged.")


if __name__ == "__main__":
    main()
