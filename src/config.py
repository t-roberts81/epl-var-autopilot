from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")

DATA_DIR = ROOT_DIR / "data"
RULES_DIR = ROOT_DIR / "rules"
SITE_DIR = ROOT_DIR / "site"
MATCHES_DIR = SITE_DIR / "matches"
PROCESSED_PATH = DATA_DIR / "processed.json"


def _bool(name: str, default: bool = False) -> bool:
    val = os.getenv(name)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "").strip()
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
    gemini_use_search_grounding: bool = _bool("GEMINI_USE_SEARCH_GROUNDING", False)

    enable_x_post: bool = _bool("ENABLE_X_POST", False)
    x_api_key: str = os.getenv("X_API_KEY", "").strip()
    x_api_secret: str = os.getenv("X_API_SECRET", "").strip()
    x_access_token: str = os.getenv("X_ACCESS_TOKEN", "").strip()
    x_access_token_secret: str = os.getenv("X_ACCESS_TOKEN_SECRET", "").strip()
    x_post_link_in_reply: bool = _bool("X_POST_LINK_IN_REPLY", False)

    site_base_url: str = os.getenv("SITE_BASE_URL", "").strip().rstrip("/")
    lookback_hours: int = int(os.getenv("LOOKBACK_HOURS", "36"))
    max_matches_per_run: int = int(os.getenv("MAX_MATCHES_PER_RUN", "4"))

    host_voice: str = os.getenv("HOST_VOICE", "en-US-AndrewMultilingualNeural").strip()
    commentator_voice: str = os.getenv("COMMENTATOR_VOICE", "en-IE-ConnorNeural").strip()
    commentator_pitch: str = os.getenv("COMMENTATOR_PITCH", "+0Hz").strip()
    commentator_rate: str = os.getenv("COMMENTATOR_RATE", "+0%").strip()

    @property
    def x_credentials_ready(self) -> bool:
        return all(
            [self.x_api_key, self.x_api_secret, self.x_access_token, self.x_access_token_secret]
        )


def load_settings() -> Settings:
    return Settings()
