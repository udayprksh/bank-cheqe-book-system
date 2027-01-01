import base64
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

# Repository root .env for local runs. Containers use real environment variables.
ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE, extra="ignore", hide_input_in_errors=True
    )

    # The application itself: a restricted account. It never falls back to another one.
    postgres_app_user: str
    postgres_app_password: SecretStr
    # Owns the tables and runs migrations. Not given to the running application.
    postgres_owner_user: str | None = None
    postgres_owner_password: SecretStr | None = None
    # The database administrator, used only to create the two accounts above.
    postgres_user: str | None = None
    postgres_password: SecretStr | None = None
    postgres_db: str
    postgres_host: str = "localhost"
    postgres_port: int = 5433
    log_level: str = "INFO"
    # Defaults to the safe setting: Secure cookies on, demo data refused.
    app_env: Literal["development", "production"] = "production"
    session_idle_minutes: int = 30
    session_max_hours: int = 8
    max_failed_logins: int = 5
    account_encryption_key: SecretStr
    account_hash_key: SecretStr

    @field_validator("account_encryption_key", "account_hash_key")
    @classmethod
    def key_is_32_bytes(cls, value: SecretStr) -> SecretStr:
        if len(base64.b64decode(value.get_secret_value(), validate=True)) != 32:
            raise ValueError("must be 32 bytes, base64 encoded")
        return value

    def _url(self, username: str | None, password: SecretStr | None, account: str) -> URL:
        if not username or password is None:
            raise RuntimeError(f"The {account} database account is not configured")
        return URL.create(
            "postgresql+psycopg",
            username=username,
            password=password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )

    @property
    def database_url(self) -> URL:
        return self._url(self.postgres_app_user, self.postgres_app_password, "application")

    @property
    def owner_database_url(self) -> URL:
        return self._url(self.postgres_owner_user, self.postgres_owner_password, "owner")

    @property
    def admin_database_url(self) -> URL:
        return self._url(self.postgres_user, self.postgres_password, "administrator")


@lru_cache
def get_settings() -> Settings:
    return Settings()
