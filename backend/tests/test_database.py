import logging

import pytest

from app.core.config import Settings, get_settings
from app.infrastructure.database import get_engine, is_database_available


@pytest.fixture
def unreachable_database(monkeypatch):
    monkeypatch.setenv("POSTGRES_HOST", "127.0.0.1")
    monkeypatch.setenv("POSTGRES_PORT", "1")  # Nothing listens on this port.
    monkeypatch.setenv("POSTGRES_PASSWORD", "top-secret")
    get_settings.cache_clear()
    get_engine.cache_clear()
    yield
    get_settings.cache_clear()
    get_engine.cache_clear()


def test_unreachable_database_is_reported_without_leaking_secrets(unreachable_database, caplog):
    with caplog.at_level(logging.WARNING):
        assert is_database_available() is False

    assert "Database check failed" in caplog.text
    assert "top-secret" not in caplog.text


def test_password_is_required(monkeypatch):
    monkeypatch.delenv("POSTGRES_PASSWORD", raising=False)

    with pytest.raises(ValueError, match="postgres_password"):
        Settings()


def test_special_characters_in_password_are_preserved():
    settings = Settings(postgres_password="p@ss/w:rd#1")

    assert settings.database_url.password == "p@ss/w:rd#1"
    assert "p@ss" not in repr(settings)
