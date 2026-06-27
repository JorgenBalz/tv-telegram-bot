"""TradingView webhook endpoint — receives alerts and triggers Telegram notifications."""

import time
import hmac
import hashlib

from fastapi import APIRouter, Header, HTTPException, Depends, Request
from sqlalchemy.orm import Session

from bot.config import config
from bot.database import (
    get_db,
    create_alarm,
    get_alarms_today,
    get_last_alarm,
    get_uptime_seconds,
    mark_telegram_sent,
)
from bot.models import TradingViewPayload, WebhookResponse, HealthResponse, AlarmListResponse, AlarmEntry
from bot.telegram_client import format_alert_message, send_telegram_alert

router = APIRouter()


def _verify_secret(received_secret: str | None) -> None:
    """Constant-time comparison of webhook secret."""
    if not received_secret:
        raise HTTPException(status_code=401, detail="Missing webhook secret")
    if not hmac.compare_digest(received_secret, config.webhook_secret):
        raise HTTPException(status_code=401, detail="Invalid webhook secret")


def _extract_indicators(payload: dict) -> list[str]:
    """Extract indicator values from payload in order (indicator_1, indicator_2, etc.)."""
    indicators = []
    for i in range(1, 5):
        # Try exact key first
        value = payload.get(f"indicator_{i}")
        # Then try any key starting with indicator_{i}_
        if value is None:
            for k, v in payload.items():
                if k.startswith(f"indicator_{i}_"):
                    value = v
                    break
        indicators.append(str(value) if value is not None else "N/A")
    return indicators


@router.post("/webhook/tradingview", response_model=WebhookResponse)
async def tradingview_webhook(
    request: Request,
    x_webhook_secret: str = Header(default=None, alias="X-Webhook-Secret"),
    db: Session = Depends(get_db),
):
    """Receive TradingView alert webhook.

    TradingView sends a JSON payload when all 4 indicators align.
    We validate the secret, store the alarm, and send Telegram notification.
    """
    start_time = time.time()

    # 1. Authenticate
    _verify_secret(x_webhook_secret)

    # 2. Parse body manually to keep raw JSON for storage
    raw_body = await request.body()
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")

    # 3. Validate required fields
    ticker = payload.get("ticker")
    timeframe = payload.get("timeframe")
    price = payload.get("price")

    if not ticker or not timeframe or price is None:
        raise HTTPException(status_code=400, detail="Missing required fields: ticker, timeframe, price")

    # 4. Extract indicator values
    indicator_values = _extract_indicators(payload)

    # 5. Store alarm in database
    alarm = create_alarm(
        db=db,
        ticker=ticker,
        timeframe=timeframe,
        price=float(price),
        raw_payload=payload,
        indicator_values=indicator_values,
    )

    # 6. Send Telegram alert (non-blocking, don't fail webhook if TG fails)
    telegram_ok = False
    tg_error = None
    try:
        message_text = format_alert_message(payload, alarm.id)
        telegram_ok = await send_telegram_alert(message_text)
    except Exception as e:
        tg_error = str(e)

    # 7. Mark delivery status
    mark_telegram_sent(db, alarm.id, error=tg_error)

    processing_ms = int((time.time() - start_time) * 1000)

    return WebhookResponse(
        status="received",
        alarm_id=alarm.id,
        telegram_sent=telegram_ok,
        processing_ms=processing_ms,
    )


@router.get("/health", response_model=HealthResponse)
def health_check(db: Session = Depends(get_db)):
    """Health check endpoint — also used for keep-alive pings."""
    alarms_today = get_alarms_today(db)
    last = get_last_alarm(db)

    last_str = None
    if last:
        last_str = last.created_at.strftime("%Y-%m-%dT%H:%M:%SZ")

    return HealthResponse(
        status="healthy",
        uptime_seconds=get_uptime_seconds(),
        alarms_today=alarms_today,
        last_alarm=last_str,
        muted=config.is_muted,
    )


@router.get("/api/alarms", response_model=AlarmListResponse)
def list_alarms(
    limit: int = 10,
    offset: int = 0,
    db: Session = Depends(get_db),
):
    """List recent alarms (for bot commands and external queries)."""
    limit = max(1, min(limit, 100))
    total, alarms = get_recent_alarms(db, limit=limit, offset=offset)

    return AlarmListResponse(
        total=total,
        alarms=[
            AlarmEntry(
                id=a.id,
                ticker=a.ticker,
                timeframe=a.timeframe,
                price=a.price,
                created_at=a.created_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
            )
            for a in alarms
        ],
    )
