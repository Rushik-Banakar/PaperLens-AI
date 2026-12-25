"""Create the limited database user that the API logs in with.

Run by the migrator as the database owner. Safe to run again: it also applies a
changed password.
"""

import os

import psycopg
from psycopg import sql

from app.core.config import get_database_settings

APP_ROLE = "app_runtime"


def provision_app_role(app_password: str) -> None:
    settings = get_database_settings()
    with psycopg.connect(
        host=settings.postgres_host,
        port=settings.postgres_port,
        user=settings.postgres_user,
        password=settings.postgres_password.get_secret_value(),
        dbname=settings.postgres_db,
        connect_timeout=5,
    ) as connection:
        role = sql.Identifier(APP_ROLE)
        exists = connection.execute(
            "SELECT 1 FROM pg_roles WHERE rolname = %s", (APP_ROLE,)
        ).fetchone()
        if not exists:
            connection.execute(sql.SQL("CREATE ROLE {}").format(role))
        connection.execute(
            # NOBYPASSRLS: this user can never skip the "only your own rows" rules.
            sql.SQL(
                "ALTER ROLE {} LOGIN NOSUPERUSER NOBYPASSRLS NOINHERIT "
                "NOCREATEDB NOCREATEROLE PASSWORD {}"
            ).format(role, sql.Literal(app_password))
        )


if __name__ == "__main__":
    provision_app_role(os.environ["APP_DB_PASSWORD"])
