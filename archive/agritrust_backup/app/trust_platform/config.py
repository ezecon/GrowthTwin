from pydantic_settings import BaseSettings, SettingsConfigDict
from pathlib import Path

class Settings(BaseSettings):
    app_name: str = "AgriTrust AI"
    environment: str = "development"
    secret_key: str = "CHANGE_ME_IN_PRODUCTION"
    access_token_expire_minutes: int = 720
    database_url: str = "sqlite:///./data/agritrust.db"
    cors_origins: str = "http://localhost:5500,http://127.0.0.1:5500"
    upload_dir: str = "./data/uploads"
    max_upload_mb: int = 5
    model_config = SettingsConfigDict(env_file=".env", env_prefix="AGRITRUST_", extra="ignore")

    @property
    def origins(self):
        return [x.strip() for x in self.cors_origins.split(",") if x.strip()]

settings = Settings()
