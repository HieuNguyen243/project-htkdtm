import os
from pathlib import Path
from decimal import Decimal
from datetime import date, datetime

import psycopg
from psycopg import sql
from psycopg.rows import dict_row
from dotenv import load_dotenv


load_dotenv(
    Path(__file__).resolve().parent / ".env.reader",
    override=False
)


ALLOWED_MARTS = {
    "mart_listings",
    "mart_market_summary",
    "mart_affordability",
    "mart_data_quality",
    "mart_affordability_by_district",
    "mart_data_quality_by_source",
    "vw_market_price",
    "vw_affordability",
    "vw_listing_quality",
    "vw_import_batch_quality",
    "vw_available_batches",
    "vw_listing_by_batch",
    "vw_raw_observation",
    "vw_batch_market_price",
    "vw_batch_affordability",
    "vw_batch_listing_quality",
    "vw_import_batch_quality",
}


def get_cloud_connection():
    required = [
        "BI_DB_HOST",
        "BI_DB_PORT",
        "BI_DB_NAME",
        "BI_DB_USER",
        "BI_DB_PASSWORD",
    ]

    missing = [
        key for key in required
        if not os.getenv(key)
    ]

    if missing:
        raise RuntimeError(
            f"Missing database configuration: {missing}"
        )

    return psycopg.connect(
        host=os.environ["BI_DB_HOST"],
        port=int(os.environ["BI_DB_PORT"]),
        dbname=os.environ["BI_DB_NAME"],
        user=os.environ["BI_DB_USER"],
        password=os.environ["BI_DB_PASSWORD"],
        sslmode="require",
        connect_timeout=10,
        options="-c default_transaction_read_only=on",
        row_factory=dict_row,
    )


def normalize_value(value):
    if isinstance(value, Decimal):
        return float(value)

    if isinstance(value, (date, datetime)):
        return value.isoformat()

    return value


def fetch_mart(table_name):
    if table_name not in ALLOWED_MARTS:
        raise ValueError("Invalid data mart")

    with get_cloud_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                sql.SQL("SELECT * FROM analytics.{}").format(
                    sql.Identifier(table_name)
                )
            )

            rows = cur.fetchall()

    return [
        {
            key: normalize_value(value)
            for key, value in row.items()
        }
        for row in rows
    ]


def fetch_available_batches():
    return fetch_mart("vw_available_batches")


def fetch_batch_listings(batch_id):
    if not isinstance(batch_id, str) or not batch_id.strip():
        raise ValueError("batch_id is required")
    with get_cloud_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT * FROM analytics.vw_listing_by_batch
                WHERE batch_id = %s
                ORDER BY listing_id
                """,
                (batch_id,),
            )
            rows = cur.fetchall()
    return [{key: normalize_value(value) for key, value in row.items()} for row in rows]
