from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "AIVOS"
    app_env: str = "dev"
    database_url: str = "sqlite:///./aivos.db"
    upload_dir: str = "uploads/videos"
    allowed_video_extensions: list[str] = [".mp4", ".ts", ".avi", ".mkv", ".mov"]

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()