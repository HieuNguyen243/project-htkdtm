from getpass import getpass
from psycopg import sql

from .config import BI_ENV
from .connection import get_connection


def main():
    if BI_ENV != "cloud_admin":
        raise RuntimeError("Cloud admin mode required")

    with get_connection() as conn:
        with conn.cursor() as cur:

            for role in ["bi_importer", "bi_reader"]:
                print(f"\nSetting password for {role}")

                password = getpass("New password: ")
                confirm = getpass("Confirm password: ")

                if password != confirm:
                    raise ValueError("Passwords do not match")

                if len(password) < 16:
                    raise ValueError(
                        "Use at least 16 characters"
                    )

                cur.execute(
                    sql.SQL(
                        "ALTER ROLE {} PASSWORD {}"
                    ).format(
                        sql.Identifier(role),
                        sql.Literal(password)
                    )
                )

    print("\nPASSWORD SETUP SUCCESS")


if __name__ == "__main__":
    main()
