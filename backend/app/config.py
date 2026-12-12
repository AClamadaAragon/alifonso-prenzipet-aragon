"""Environment-backed settings. Secrets stay on the server."""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Alifonso prenzipet D'ARAGÓN"
    environment: str = "development"
    openai_api_key: str = ""
    openai_model: str = "gpt-4.1-mini"
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""
    max_input_chars: int = 12000
    max_history_messages: int = 20

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
