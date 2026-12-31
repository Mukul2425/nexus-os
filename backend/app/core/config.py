from functools import lru_cache
from typing import ClassVar

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    ENVIRONMENT: str = Field(
        default="development"
    )

    VERSION: ClassVar[str] = "1.10.0"

    LLM_PROVIDER: str = Field(
        default="gemini"
    )

    BETA_INVITE_CODE: SecretStr | None = None
    HOURLY_OPERATIONS: int = Field(default=60, gt=0)
    DEMO_ONLY: bool = False
    GEMINI_API_KEY: str
    MAX_DOCUMENT_BYTES: int = Field(default=1_048_576, gt=0)
    MAX_DOCUMENT_CHUNKS: int = Field(default=128, gt=0)
    CHROMA_PATH: str = "./chroma_data"
    EVALUATION_CHROMA_PATH: str = "./evaluation/chroma_data"
    EMBEDDING_CACHE_PATH: str = "./evaluation/embedding_cache.json"

    DATABASE_URL: str = Field(
        default="sqlite:///./nexus.db"
    )

    # ---------------------------------------------------------
    # Gemini request safety
    # ---------------------------------------------------------

    GEMINI_TIMEOUT_SECONDS: float = Field(
        default=20.0,
        gt=0,
    )

    GEMINI_MAX_RETRIES: int = Field(
        default=1,
        ge=1,
    )

    GEMINI_RETRY_INITIAL_DELAY_SECONDS: float = Field(
        default=1.0,
        ge=0,
    )

    GEMINI_RETRY_MAX_DELAY_SECONDS: float = Field(
        default=3.0,
        ge=0,
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()