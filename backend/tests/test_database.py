import logging

import pytest

from app.core.config import AuthSettings, DatabaseSettings
from app.infrastructure.database import is_database_available


def test_unreachable_database_is_reported_without_leaking_secrets(monkeypatch, caplog):
    monkeypatch.setenv("POSTGRES_HOST", "127.0.0.1")
    monkeypatch.setenv("POSTGRES_PORT", "1")  # Nothing listens on this port.
    monkeypatch.setenv("POSTGRES_PASSWORD", "top-secret")

    with caplog.at_level(logging.WARNING):
        assert is_database_available() is False

    assert "Database check failed" in caplog.text
    assert "top-secret" not in caplog.text


def test_secrets_are_required(monkeypatch):
    monkeypatch.delenv("POSTGRES_PASSWORD", raising=False)
    monkeypatch.setenv("JWT_SECRET", "too-short")

    with pytest.raises(ValueError, match="postgres_password"):
        DatabaseSettings()
    with pytest.raises(ValueError, match="jwt_secret"):
        AuthSettings()


def test_special_characters_in_password_are_preserved():
    settings = DatabaseSettings(postgres_password="p@ss/w:rd#1")

    assert settings.database_url.password == "p@ss/w:rd#1"
    assert "p@ss" not in repr(settings)
