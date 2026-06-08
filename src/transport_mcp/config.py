from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    yandex_geocoder_api_key: str = Field(default="", alias="YANDEX_GEOCODER_API_KEY")

    host: str = Field(default="127.0.0.1", alias="TRANSPORT_MCP_HOST")
    port: int = Field(default=8000, alias="TRANSPORT_MCP_PORT")

    schedule_cache_ttl_hours: int = Field(default=24, alias="SCHEDULE_CACHE_TTL_HOURS")

    overpass_url: str = Field(
        default="https://overpass-api.de/api/interpreter",
        alias="OVERPASS_URL",
    )
    overpass_area_name: str = Field(default="Томская область", alias="OVERPASS_AREA_NAME")
    overpass_admin_level: str = Field(default="4", alias="OVERPASS_ADMIN_LEVEL")
    overpass_timeout_s: float = Field(default=25.0, alias="OVERPASS_TIMEOUT_S")
    overpass_sync_ttl_hours: int = Field(default=168, alias="OVERPASS_SYNC_TTL_HOURS")
    overpass_min_stops_threshold: int = Field(default=3, alias="OVERPASS_MIN_STOPS")
    overpass_enabled: bool = Field(default=True, alias="OVERPASS_ENABLED")

    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    db_path: Path = PROJECT_ROOT / "data" / "transport.db"
    cache_dir: Path = PROJECT_ROOT / "data" / "cache"


def get_settings() -> Settings:
    return Settings()
