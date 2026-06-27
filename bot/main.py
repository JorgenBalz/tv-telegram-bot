"""FastAPI application entry point."""

import logging
import sys

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from bot.config import config
from bot.database import init_db
from bot.handlers.webhook import router as webhook_router
from bot.telegram_client import get_telegram_app

# --- Logging ---
logging.basicConfig(
    level=getattr(logging, config.log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("tradebot")

# --- FastAPI App ---
app = FastAPI(
    title="TradingView → Telegram Alert Bot",
    description="Receives TradingView webhooks and sends Telegram alerts when all 4 indicators align.",
    version="1.0.0",
)

# CORS — allow TradingView to POST to our webhook
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Startup ---
@app.on_event("startup")
async def startup():
    """Initialize database and Telegram bot on startup."""
    logger.info("🚀 Starting TradingView Alert Bot...")

    # Init SQLite tables
    init_db()
    logger.info("✅ Database initialized")

    # Init Telegram bot (just the application, no polling since we use webhooks)
    tg_app = get_telegram_app()
    await tg_app.initialize()
    logger.info("✅ Telegram bot initialized")

    logger.info(f"📡 Webhook endpoint: /webhook/tradingview")
    logger.info(f"💚 Health check: /health")
    logger.info(f"🔧 Log level: {config.log_level}")


# --- Routers ---
app.include_router(webhook_router)


# --- Root redirect ---
@app.get("/")
def root():
    return {
        "name": "TradingView → Telegram Alert Bot",
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs",
        "health": "/health",
    }
