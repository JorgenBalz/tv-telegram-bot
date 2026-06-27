"""Database layer — SQLite via SQLAlchemy."""

import json
import time
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    Integer,
    String,
    create_engine,
    func,
)
from sqlalchemy.orm import declarative_base, sessionmaker

from bot.config import config

# --- Engine & Session ---
engine = create_engine(
    f"sqlite:///{config.database_path}",
    connect_args={"check_same_thread": False},  # SQLite threading
    echo=False,
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# --- Models ---
class Alarm(Base):
    """Stores every TradingView webhook hit."""

    __tablename__ = "alarms"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ticker = Column(String, nullable=False)
    timeframe = Column(String, nullable=False)
    price = Column(Float, nullable=False)
    indicator_1_value = Column(String, nullable=True)
    indicator_2_value = Column(String, nullable=True)
    indicator_3_value = Column(String, nullable=True)
    indicator_4_value = Column(String, nullable=True)
    raw_payload = Column(String, nullable=False)  # Full JSON for debugging
    telegram_sent = Column(Boolean, default=False)
    telegram_error = Column(String, nullable=True)
    created_at = Column(DateTime, default=func.now())


class BotState(Base):
    """Key-value store for bot settings (mute, etc.)."""

    __tablename__ = "bot_state"

    key = Column(String, primary_key=True)
    value = Column(String, nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())


# --- Init ---
def init_db() -> None:
    """Create tables if they don't exist."""
    Base.metadata.create_all(bind=engine)


# --- Helpers ---
def get_db():
    """Generator for FastAPI dependency injection."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# --- Alarm CRUD ---
def create_alarm(
    db,
    ticker: str,
    timeframe: str,
    price: float,
    raw_payload: dict,
    indicator_values: list[str],
) -> Alarm:
    """Persist a new alarm."""
    alarm = Alarm(
        ticker=ticker,
        timeframe=timeframe,
        price=price,
        indicator_1_value=indicator_values[0] if len(indicator_values) > 0 else None,
        indicator_2_value=indicator_values[1] if len(indicator_values) > 1 else None,
        indicator_3_value=indicator_values[2] if len(indicator_values) > 2 else None,
        indicator_4_value=indicator_values[3] if len(indicator_values) > 3 else None,
        raw_payload=json.dumps(raw_payload, ensure_ascii=False),
    )
    db.add(alarm)
    db.commit()
    db.refresh(alarm)
    return alarm


def get_recent_alarms(db, limit: int = 10, offset: int = 0):
    """Get alarms ordered by newest first."""
    total = db.query(func.count(Alarm.id)).scalar()
    alarms = (
        db.query(Alarm)
        .order_by(Alarm.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return total, alarms


def get_alarms_today(db) -> int:
    """Count alarms created since midnight UTC today."""
    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    return db.query(Alarm).filter(Alarm.created_at >= today).count()


def get_last_alarm(db):
    """Get the most recent alarm."""
    return db.query(Alarm).order_by(Alarm.created_at.desc()).first()


def mark_telegram_sent(db, alarm_id: int, error: str = None):
    """Update alarm with Telegram delivery status."""
    alarm = db.query(Alarm).filter(Alarm.id == alarm_id).first()
    if alarm:
        alarm.telegram_sent = error is None
        alarm.telegram_error = error
        db.commit()


# --- BotState helpers ---
def get_bot_state(db, key: str, default: str = None) -> str:
    """Read a bot state value."""
    row = db.query(BotState).filter(BotState.key == key).first()
    return row.value if row else default


def set_bot_state(db, key: str, value: str) -> None:
    """Write a bot state value."""
    row = db.query(BotState).filter(BotState.key == key).first()
    if row:
        row.value = value
    else:
        row = BotState(key=key, value=value)
        db.add(row)
    db.commit()


# --- Startup ---
_app_start_time = time.time()


def get_uptime_seconds() -> float:
    return time.time() - _app_start_time
