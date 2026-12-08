"""Application configuration loaded strictly on the backend from environment variables."""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent
SAMPLE_REPO_DIR = PROJECT_ROOT / "sample-demo-repo"
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

load_dotenv(BASE_DIR / ".env")


class Settings:
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
    FALLBACK_MODELS: list[str] = [
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-3-flash-preview",
    ]
    JWT_SECRET: str = os.getenv("JWT_SECRET", "codeguard-dev-jwt-secret-change-me").strip()
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = int(os.getenv("JWT_EXPIRE_MINUTES", "720"))
    GITHUB_TOKEN: str = os.getenv("GITHUB_TOKEN", "").strip()
    DB_PATH: Path = DATA_DIR / "codeguard.db"
    STAGED_OUTPUT_DIR: Path = DATA_DIR / "staged_outputs"
    MAX_AGENT_TURNS: int = 14
    MAX_FILE_BYTES: int = 200_000
    CORS_ORIGINS: list[str] = [
        origin.strip().rstrip("/")
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173",
        ).split(",")
        if origin.strip()
    ]


settings = Settings()
settings.STAGED_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
