"""All settings come from environment variables (or a .env file in the project root)."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")


def env(name: str, default: str) -> str:
    return os.getenv(name, "").strip() or default


@dataclass(frozen=True)
class Settings:
    # Empty means the built-in database (see db.py). Set it when the app runs on a server.
    database_url: str = env("DATABASE_URL", "")

    # Without a key the app runs in offline mode: good for tests, not for real answers.
    gemini_api_key: str = env("GEMINI_API_KEY", "")
    chat_model: str = env("CHAT_MODEL", "gemini-3.8-flash")
    chat_base_url: str = env(
        "CHAT_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai"
    )
    embed_model: str = env("EMBED_MODEL", "gemini-embedding-2")
    embed_base_url: str = env("EMBED_BASE_URL", "https://generativelanguage.googleapis.com/v1beta")

    # How Urdu PDF pages are read: auto, gemini, tesseract, or text (the PDF's own text layer).
    ocr_engine: str = env("OCR_ENGINE", "auto")

    # Needed to upload or delete through the website. Empty means both are switched off.
    admin_token: str = env("ADMIN_TOKEN", "")
    questions_per_minute: int = int(env("QUESTIONS_PER_MINUTE", "6"))
    questions_per_day: int = int(env("QUESTIONS_PER_DAY", "300"))

    max_upload_mb: int = 15
    max_pages: int = 150

    @property
    def offline(self) -> bool:
        return not self.gemini_api_key


settings = Settings()

EMBED_DIM = 768  # must match vector(768) in schema.sql
