"""Check the configured shared connection without printing credentials."""
from .connection import get_connection


def main():
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT current_database(), current_user, current_setting('transaction_read_only')")
            database, user, read_only = cur.fetchone()
    print(f"CONNECTION SUCCESS: database={database}, user={user}, read_only={read_only}")


if __name__ == "__main__":
    main()
