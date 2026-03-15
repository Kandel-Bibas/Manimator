from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    gemini_api_key: str
    gemini_model: str = "gemini-3.1"
    database_url: str = "sqlite+aiosqlite:///storage/manimator.db"
    manim_quality: str = "m"
    max_retry_attempts: int = 3
    cors_origins: list[str] = ["http://localhost:5173"]

    model_config = {"env_file": ".env"}


settings = Settings()
