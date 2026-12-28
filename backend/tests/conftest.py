"""Shared test setup: a real, temporary PostgreSQL started in Docker."""

import os

# This helper container is not needed: the fixture below always removes the database.
os.environ["TESTCONTAINERS_RYUK_DISABLED"] = "true"

import httpx2
import psycopg
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from helpers import FakeAi, FakeSearchModels
from testcontainers.community.postgres import PostgresContainer

from app.ai import gateway
from app.concepts import meanings
from app.core.config import (
    get_ai_settings,
    get_auth_settings,
    get_database_settings,
    get_demo_settings,
)
from app.infrastructure.database import get_engine
from app.infrastructure.provision import provision_app_role
from app.main import app
from app.papers import arxiv
from app.search import local_models

ORIGIN = "http://localhost:3000"
APP_PASSWORD = "app-test-password"


def clear_caches():
    get_ai_settings.cache_clear()
    get_auth_settings.cache_clear()
    get_database_settings.cache_clear()
    get_demo_settings.cache_clear()
    get_engine.cache_clear()


@pytest.fixture(autouse=True)
def auth_environment(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "test-secret-that-is-long-enough-123")
    monkeypatch.setenv("WEB_ORIGINS", ORIGIN)
    monkeypatch.setenv("COOKIE_SECURE", "false")
    # Tests must never use a real key or the real AI service.
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.delenv("CLOUDFLARE_ACCOUNT_ID", raising=False)
    monkeypatch.delenv("CLOUDFLARE_API_TOKEN", raising=False)
    monkeypatch.setattr(gateway, "new_client", lambda: pytest.fail("Tried to call the AI service"))
    monkeypatch.setattr(gateway, "_paused_until", {})
    # Most tests are about new explanations, so the list of known meanings is empty.
    monkeypatch.setattr(meanings, "load", lambda: {})
    monkeypatch.setattr(arxiv, "PAUSE", 0)
    models = FakeSearchModels()
    for name in ("count_tokens", "embed_question", "embed_passages", "rate"):
        monkeypatch.setattr(local_models, name, getattr(models, name))
    clear_caches()
    yield
    clear_caches()


@pytest.fixture
def ai(monkeypatch):
    fake = FakeAi()
    client = lambda: httpx2.Client(transport=httpx2.MockTransport(fake.handle))  # noqa: E731
    monkeypatch.setattr(gateway, "new_client", client)
    return fake


@pytest.fixture
def cloudflare(monkeypatch):
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "0123456789abcdef" * 2)
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "cloudflare-key")
    get_ai_settings.cache_clear()


@pytest.fixture(scope="session")
def postgres():
    """Create the database the same way the migrator does."""
    with PostgresContainer("pgvector/pgvector:pg16", username="owner", dbname="test") as container:
        with pytest.MonkeyPatch.context() as env:
            env.setenv("POSTGRES_HOST", "127.0.0.1")
            env.setenv("POSTGRES_PORT", str(container.get_exposed_port(5432)))
            env.setenv("POSTGRES_USER", "owner")
            env.setenv("POSTGRES_PASSWORD", container.password)
            env.setenv("POSTGRES_DB", "test")
            clear_caches()
            provision_app_role(APP_PASSWORD)
            command.upgrade(Config("alembic.ini"), "head")
            clear_caches()
        yield container


@pytest.fixture
def owner_connection(postgres):
    """Connect as the database owner, who can see everything."""
    with psycopg.connect(
        host="127.0.0.1",
        port=postgres.get_exposed_port(5432),
        user="owner",
        password=postgres.password,
        dbname="test",
        autocommit=True,
    ) as connection:
        yield connection


@pytest.fixture
def database(postgres, owner_connection, monkeypatch):
    """Point the application at an empty test database, using its limited user."""
    owner_connection.execute("TRUNCATE users, login_attempts CASCADE")
    monkeypatch.setenv("POSTGRES_HOST", "127.0.0.1")
    monkeypatch.setenv("POSTGRES_PORT", str(postgres.get_exposed_port(5432)))
    monkeypatch.setenv("POSTGRES_USER", "app_runtime")
    monkeypatch.setenv("POSTGRES_PASSWORD", APP_PASSWORD)
    monkeypatch.setenv("POSTGRES_DB", "test")
    clear_caches()
    yield
    get_engine().dispose()


@pytest.fixture
def new_browser(database):
    """Return a function that opens a new browser with its own cookies."""
    return lambda: TestClient(app, base_url=ORIGIN, headers={"Origin": ORIGIN})


@pytest.fixture
def browser(new_browser):
    return new_browser()


@pytest.fixture
def new_user(new_browser):
    def sign_up(name):
        browser = new_browser()
        details = {
            "email": f"{name}@example.com",
            "password": "correct horse battery",
            "display_name": name,
        }
        assert browser.post("/api/v1/auth/register", json=details).status_code == 201
        return browser

    return sign_up


@pytest.fixture
def ada(new_user):
    return new_user("ada")
