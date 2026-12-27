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
        **settings.connect_args,
    ) as connection:
        role = sql.Identifier(APP_ROLE)
        exists = connection.execute(
            "SELECT 1 FROM pg_roles WHERE rolname = %s", (APP_ROLE,)
        ).fetchone()
        if not exists:
            connection.execute(sql.SQL("CREATE ROLE {}").format(role))
        connection.execute(
            sql.SQL("ALTER ROLE {} LOGIN NOINHERIT NOCREATEDB NOCREATEROLE PASSWORD {}").format(
                role, sql.Literal(app_password)
            )
        )
        # This user must never skip the "only your own rows" rules. New roles cannot, and at a
        # hosting service the owner is not allowed to change it, so only check it.
        is_too_strong = connection.execute(
            "SELECT rolsuper OR rolbypassrls FROM pg_roles WHERE rolname = %s", (APP_ROLE,)
        ).fetchone()[0]
        if is_too_strong:
            raise RuntimeError(f"The role {APP_ROLE} can skip the row rules. Delete it first.")


if __name__ == "__main__":
    provision_app_role(os.environ["APP_DB_PASSWORD"])
