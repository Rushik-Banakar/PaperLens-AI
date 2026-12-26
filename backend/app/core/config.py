"""Application settings, read from environment variables."""

from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings
from sqlalchemy import URL


class DatabaseSettings(BaseSettings):
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_user: str = "app_runtime"
    postgres_password: SecretStr  # No default: a missing password must be an error.
    postgres_db: str = "paperlens"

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


class SearchSettings(BaseSettings):
    # The folder with the two search models. Empty: the usual folder of the library.
    search_models_dir: str | None = None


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
