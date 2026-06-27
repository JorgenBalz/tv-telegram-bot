"""Pydantic models for request/response validation."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class TradingViewPayload(BaseModel):
    """Expected payload from TradingView webhook alert."""

    ticker: str = Field(..., description="Trading pair, e.g. BTCUSDT")
    timeframe: str = Field(..., description="Chart timeframe, e.g. 1h, 4h, 1d")
    price: float = Field(..., description="Trigger price")
    timestamp: Optional[str] = Field(
        default=None, description="ISO timestamp from TradingView"
    )
    message: Optional[str] = Field(
        default=None, description="Custom alert message from TradingView"
    )

    # The 4 indicator fields — all optional because user may name them differently
    # We accept any field name starting with indicator_
    model_config = {"extra": "allow"}


class WebhookResponse(BaseModel):
    """Response returned to TradingView after receiving webhook."""

    status: str
    alarm_id: int
    telegram_sent: bool
    processing_ms: int


class AlarmEntry(BaseModel):
    """Single alarm record for API responses."""

    id: int
    ticker: str
    timeframe: str
    price: float
    created_at: str


class AlarmListResponse(BaseModel):
    """Paginated list of alarms."""

    total: int
    alarms: list[AlarmEntry]


class HealthResponse(BaseModel):
    """Health check response."""

    status: str
    uptime_seconds: float
    alarms_today: int
    last_alarm: Optional[str] = None
    muted: bool = False
