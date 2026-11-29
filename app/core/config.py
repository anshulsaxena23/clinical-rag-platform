from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration settings loaded from environment or .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "clinical-rag-platform"
    app_environment: str = "development"
    database_url: str
    qdrant_url: str = "http://localhost:6333"


settings = Settings()
