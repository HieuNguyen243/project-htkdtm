from getpass import getpass

import psycopg

from .config import DB_CONFIG, BI_ENV


def main():
    if BI_ENV != "cloud_admin":
        raise RuntimeError("Cloud admin mode required")

    project_ref = DB_CONFIG["user"].split(".", 1)[1]

    for role in ["bi_importer", "bi_reader"]:

        config = DB_CONFIG.copy()

        config["user"] = f"{role}.{project_ref}"
        config["password"] = getpass(
            f"Password for {role}: "
        )

        try:
            with psycopg.connect(**config) as conn:
                with conn.cursor() as cur:
                    cur.execute("""
                        SELECT current_database(),
                               current_user
                    """)

                    print(
                        "CONNECTION SUCCESS:",
                        cur.fetchone()
                    )

        except psycopg.Error as exc:
            print(f"CONNECTION FAILED: {role}")
            print(type(exc).__name__)


if __name__ == "__main__":
    main()
