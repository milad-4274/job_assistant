from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file="../.env", extra="ignore")
    database_url: str = "sqlite:///./jobtailor.db"
    artifact_root: Path = Path("/data/artifacts")
    cv_template_root: Path = Path("/cv")
    cv_template_root_de: Path = Path("/cv_de")
    cover_letter_template_root: Path = Path("/cover_letter")
    cover_letter_template_root_de: Path = Path("/cover_letter_de")
    cors_origins: str = "http://localhost:5173"
    openai_api_key: str | None = None
    openai_model: str = "gpt-5.6"

settings = Settings()
