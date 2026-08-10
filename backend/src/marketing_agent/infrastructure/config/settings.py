from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Intelligent Marketing Agent"
    app_env: str = "development"
    llm_provider: str = "rule_based"
    vector_store_provider: str = "in_memory"
    gemini_api_key: str = ""
    gemini_text_model: str = "gemini-3.5-flash"
    gemini_image_model: str = "gemini-3.1-flash-image"
    database_url: str = "sqlite+pysqlite:///./ima.db"
    asset_storage_path: str = "./storage/assets"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


@lru_cache
def get_settings() -> Settings:
    return Settings()
