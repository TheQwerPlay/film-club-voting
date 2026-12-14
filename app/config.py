from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "sqlite:///./data/club.db"
    max_votes_per_meeting: int = 3  # R3
    min_quorum: int = 2  # R10
    cors_origins: list[str] = ["*"]  # нужно для фронтенда из ЛР7

    model_config = SettingsConfigDict(env_prefix="CLUB_", env_file=".env", extra="ignore")


settings = Settings()
