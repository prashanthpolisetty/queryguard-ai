from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    app_env: str = "production"
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = ""
    practice_database_url: SecretStr = SecretStr("")
    sql_timeout_seconds: float = Field(5, gt=0, le=10)
    chat_timeout_seconds: float = Field(25, gt=0, le=27)
    connect_timeout_seconds: float = Field(50, gt=0, le=55)
    max_sql_retries: int = Field(2, ge=0, le=2)
    session_ttl_seconds: int = Field(3600, gt=0)
    allow_local_database: bool = False
    enable_demo_dashboard: bool = False

    @property
    def local(self):
        return self.app_env == "development" and self.allow_local_database


settings = Settings()
