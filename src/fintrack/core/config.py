from functools import lru_cache
from typing import Literal, Self

from pydantic import PostgresDsn, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    environment: Literal["development", "test", "production"] = "development"
    database_url: PostgresDsn
    jwt_secret_key: SecretStr
    jwt_access_ttl_minutes: int = 15
    jwt_refresh_ttl_days: int = 7
    cors_origins: list[str] = []
    log_level: str = "INFO"

    @model_validator(mode="after")
    def check_production(self) -> Self:
        if self.environment == "production":
            if len(self.jwt_secret_key.get_secret_value()) < 32:
                raise ValueError("jwt_secret_key fraca em produção")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
