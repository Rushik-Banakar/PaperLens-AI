"""Move the demo papers from the database on this computer to the one of the online demo.

    python -m app.demo.data export <email of the account with the papers> <file>
    python -m app.demo.data import <file>

Both run as the database owner. The file holds complete papers, so it never goes to Git.
"""

import sys
import zipfile

import psycopg
from psycopg import sql

from app.core.config import get_database_settings
from app.demo.tables import DEMO_ID, TABLES, columns_of, values_for_copy

DEMO_EMAIL = "papers@demo.invalid"
FILES = {"paper_files": {}}  # Only in the demo account, never copied for guests.


def export_demo(connection: psycopg.Connection, email: str, path: str) -> dict[str, int]:
    found = connection.execute("SELECT id FROM users WHERE email = %s", (email,)).fetchone()
    if found is None:
        raise SystemExit("There is no account with this email.")
    counts = {}
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in TABLES | FILES:
            query = sql.SQL("COPY (SELECT {} FROM {} WHERE owner_id = {}) TO STDOUT").format(
                _columns(name), sql.Identifier(name), sql.Literal(found[0])
            )
            rows = 0
            with (
                archive.open(f"{name}.copy", "w") as file,
                connection.cursor() as cursor,
                cursor.copy(query) as copy,
            ):
                for data in copy:
                    file.write(data)
                    rows += 1  # PostgreSQL sends one row at a time.
            counts[name] = rows
    return counts


def import_demo(connection: psycopg.Connection, path: str) -> dict[str, int]:
    """Replace the demo account. Does everything or nothing."""
    counts, papers = {}, []
    with connection.transaction(), zipfile.ZipFile(path) as archive:
        # The rules of the tables also apply to the owner, so act as the demo account.
        connection.execute("SELECT set_config('app.owner_id', %s, true)", (str(DEMO_ID),))
        connection.execute("DELETE FROM users WHERE id = %s", (DEMO_ID,))
        connection.execute(
            "INSERT INTO users (id, email, password_hash) VALUES (%s, %s, '!')",
            (DEMO_ID, DEMO_EMAIL),
        )
        for name in TABLES | FILES:
            target, columns = sql.Identifier(name), _columns(name)
            # COPY cannot write into a table with such rules, so it takes a detour.
            connection.execute(
                sql.SQL(
                    "CREATE TEMP TABLE incoming ON COMMIT DROP AS SELECT {} FROM {} WITH NO DATA"
                ).format(columns, target)
            )
            with (
                connection.cursor() as cursor,
                cursor.copy(sql.SQL("COPY incoming ({}) FROM STDIN").format(columns)) as copy,
                archive.open(f"{name}.copy") as file,
            ):
                while data := file.read(1024 * 1024):
                    copy.write(data)
            if name == "papers":
                papers = [row[0] for row in connection.execute("SELECT id FROM incoming")]
            values = ", ".join(values_for_copy(name, DEMO_ID, papers, {}))
            counts[name] = connection.execute(
                sql.SQL("INSERT INTO {} ({}) SELECT {} FROM incoming").format(
                    target, columns, sql.SQL(values)
                )
            ).rowcount
            connection.execute("DROP TABLE incoming")
    return counts


def _columns(name: str) -> sql.Composed:
    return sql.SQL(", ").join(map(sql.Identifier, columns_of(name)))


def main() -> None:
    settings = get_database_settings()
    with psycopg.connect(
        host=settings.postgres_host,
        port=settings.postgres_port,
        user=settings.postgres_user,
        password=settings.postgres_password.get_secret_value(),
        dbname=settings.postgres_db,
        **settings.connect_args,
    ) as connection:
        match sys.argv[1:]:
            case ["export", email, path]:
                counts = export_demo(connection, email, path)
            case ["import", path]:
                counts = import_demo(connection, path)
            case _:
                raise SystemExit(__doc__)
    for name, count in counts.items():
        print(f"{name}: {count}")


if __name__ == "__main__":
    main()
