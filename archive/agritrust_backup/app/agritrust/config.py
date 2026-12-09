from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """AgriTrust settings. Every variable is prefixed AGRITRUST_ so it never clashes with GrowthTwin's own .env."""
    model_config = SettingsConfigDict(env_file=".env", env_prefix="AGRITRUST_", extra="ignore")

    app_name: str = "AgriTrust AI"
    environment: str = "development"
    database_url: str = "sqlite:///./agritrust.db"   # use a Postgres URL in prod; Fly.io disks are ephemeral
    upload_dir: str = "./uploads/agritrust"
    max_upload_mb: int = 5


settings = Settings()
