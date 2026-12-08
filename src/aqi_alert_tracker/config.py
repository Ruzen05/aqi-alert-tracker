"""Configuration loader for AQI Alert Tracker."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, Field

load_dotenv()


class AqiConfig(BaseModel):
    """Database path, alert thresholds, cooldown minutes, and optional webhook URL."""

    db_path: Path = Field(default_factory=lambda: Path("data/aqi_tracker.db"))
    default_threshold: int = Field(default=150, ge=1)
    cooldown_minutes: int = Field(default=120, ge=0)
    webhook_url: str | None = None

    @classmethod
    def from_env(cls) -> AqiConfig:
        """Load configuration from environment variables."""
        wh = os.getenv("AQI_WEBHOOK_URL", "").strip() or None
        return cls(
            db_path=Path(os.getenv("AQI_DB_PATH", "data/aqi_tracker.db")),
            default_threshold=int(os.getenv("AQI_DEFAULT_THRESHOLD", "150")),
            cooldown_minutes=int(os.getenv("AQI_ALERT_COOLDOWN_MINUTES", "120")),
            webhook_url=wh,
        )
