from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(BACKEND_ROOT.parent / ".env", BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    database_url: str = "sqlite+aiosqlite:///./data/actmind.db"
    jwt_secret_key: str = "development-only-change-me-at-least-32-bytes"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 120
    demo_username: str = "demo"
    demo_password: str = "demo123456"

    llm_provider: Literal["mock", "deepseek", "qwen"] = "mock"
    llm_model: str = "deepseek-v4-flash"
    llm_temperature: float = 0.2
    llm_timeout_seconds: float = 30
    deepseek_api_key: str | None = None
    deepseek_base_url: str = "https://api.deepseek.com"
    qwen_api_key: str | None = None
    qwen_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    qwen_model: str = "qwen-plus"

    embedding_provider: Literal["mock", "aliyun"] = "mock"
    embedding_model: str = "text-embedding-v4"
    embedding_dimensions: int = 1024
    dashscope_api_key: str | None = None
    aliyun_embedding_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"

    frontend_origin: str = "http://localhost:5173"
    config_dir: Path = Field(default=BACKEND_ROOT / "configs")


@lru_cache
def get_settings() -> Settings:
    return Settings()
