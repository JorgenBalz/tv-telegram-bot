"""Configuration management — loads from environment variables."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# Load .env file from project root if it exists
_env_path = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(_env_path)


@dataclass(frozen=True)
class Config:
    """Application configuration — immutable after creation."""

    # TradingView webhook
    webhook_secret: str

    # Telegram
    telegram_bot_token: str
    telegram_chat_id: int

    # Server
    port: int
    host: str

    # Database
    database_path: Path

    # Optional
    log_level: str = "INFO"
    render_external_url: str = ""

    @property
    def is_muted(self) -> bool:
        """Read mute state from a simple flag file (survives restarts)."""
        flag_file = self.database_path.parent / ".muted"
        return flag_file.exists()

    def set_muted(self, muted: bool) -> None:
        """Set or clear the mute flag."""
        flag_file = self.database_path.parent / ".muted"
        if muted:
            flag_file.touch()
        else:
            flag_file.unlink(missing_ok=True)


def load_config() -> Config:
    """Load configuration from environment variables."""
    # Database path — default to project root, use /data on Render
    db_dir = Path(os.environ.get("DATABASE_DIR", "."))
    db_dir.mkdir(parents=True, exist_ok=True)

    return Config(
        webhook_secret=os.environ["WEBHOOK_SECRET"],
        telegram_bot_token=os.environ["TELEGRAM_BOT_TOKEN"],
        telegram_chat_id=int(os.environ["TELEGRAM_CHAT_ID"]),
        port=int(os.environ.get("PORT", "8000")),
        host=os.environ.get("HOST", "0.0.0.0"),
        database_path=db_dir / "alarms.db",
        log_level=os.environ.get("LOG_LEVEL", "INFO"),
        render_external_url=os.environ.get("RENDER_EXTERNAL_URL", ""),
    )


# Singleton instance — imported by other modules
config = load_config()
