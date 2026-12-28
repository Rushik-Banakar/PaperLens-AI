"""Application settings, read from environment variables."""

from functools import lru_cache
from typing import Any

import certifi
from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings
from sqlalchemy import URL


class DatabaseSettings(BaseSettings):
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_user: str = "app_runtime"
    postgres_password: SecretStr  # No default: a missing password must be an error.
    postgres_db: str = "paperlens"
    postgres_connect_timeout: int = 3  # Seconds. A sleeping hosted database needs more.
    # For a database on the internet: encrypt, and only talk to the real server.
    postgres_tls: bool = False

    @property
    def connect_args(self) -> dict[str, Any]:
        args: dict[str, Any] = {"connect_timeout": self.postgres_connect_timeout}
        if self.postgres_tls:
            args |= {"sslmode": "verify-full", "sslrootcert": certifi.where()}
        return args

    @property
    def database_url(self) -> URL:
        # URL.create escapes special characters in the password for us.
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )


class AuthSettings(BaseSettings):
    jwt_secret: SecretStr = Field(min_length=32)
    # Secure cookies are only sent over HTTPS. Turn this off only for local development.
    cookie_secure: bool = True
    # Comma-separated addresses of the web app that may change data.
    web_origins: str = "http://localhost:3000"

    @property
    def allowed_origins(self) -> frozenset[str]:
        return frozenset(o.strip() for o in self.web_origins.split(",") if o.strip())


class AiSettings(BaseSettings):
    # Optional: without a key, everything except AI features works.
    groq_api_key: SecretStr | None = None
    # A second provider, for when the free quota of the first is used up. Both or none.
    cloudflare_account_id: str | None = Field(default=None, pattern=r"^([0-9a-f]{32})?$")
    cloudflare_api_token: SecretStr | None = None


class SearchSettings(BaseSettings):
    # The folder with the two search models. Empty: the usual folder of the library.
    search_models_dir: str | None = None


class DemoSettings(BaseSettings):
    """For the public demo on free servers. Off in the normal app."""

    # Visitors get guest accounts with ready papers. Nobody can register or add papers, and the
    # ranking model stays off, because it does not fit into the free plan.
    demo_mode: bool = False
    # The website proves with it that a request came through the website. So nobody can go
    # around it, and the visitor's address that it sends can be trusted.
    proxy_secret: SecretStr | None = Field(default=None, min_length=32)

    @model_validator(mode="after")
    def check_secret(self):
        if self.demo_mode and self.proxy_secret is None:
            raise ValueError("DEMO_MODE needs PROXY_SECRET")
        return self


@lru_cache
def get_demo_settings() -> DemoSettings:
    return DemoSettings()


@lru_cache
def get_search_settings() -> SearchSettings:
    return SearchSettings()


@lru_cache
def get_ai_settings() -> AiSettings:
    return AiSettings()


@lru_cache
def get_database_settings() -> DatabaseSettings:
    return DatabaseSettings()


@lru_cache
def get_auth_settings() -> AuthSettings:
    return AuthSettings()
