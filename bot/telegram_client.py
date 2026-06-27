"""Telegram Bot — message sending and command handling."""

import asyncio
from datetime import datetime, timezone

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
)

from bot.config import config
from bot.database import (
    SessionLocal,
    get_alarms_today,
    get_last_alarm,
    get_recent_alarms,
    get_uptime_seconds,
    set_bot_state,
    get_bot_state,
)


# --- Message Builder ---
def format_alert_message(payload: dict, alarm_id: int) -> str:
    """Build a rich HTML-formatted Telegram alert message."""
    ticker = payload.get("ticker", "Unknown")
    timeframe = payload.get("timeframe", "Unknown")
    price = payload.get("price", 0)
    message = payload.get("message", "")

    # Try to parse timestamp
    ts_raw = payload.get("timestamp", "")
    try:
        dt = datetime.fromisoformat(ts_raw.replace("Z", "+00:00"))
        signal_time = dt.strftime("%d.%m.%Y %H:%M UTC")
    except Exception:
        signal_time = datetime.now(timezone.utc).strftime("%d.%m.%Y %H:%M UTC")

    # Extract indicator values from payload (any key starting with "indicator_")
    indicators = []
    for i in range(1, 5):
        key = f"indicator_{i}"
        # Look for exact match or any key containing indicator_{i}_
        value = payload.get(key)
        if value is None:
            for k, v in payload.items():
                if k.startswith(f"indicator_{i}_"):
                    value = v
                    break
        indicators.append(value if value else "N/A")

    # Build indicator lines
    indicator_names = ["Trend", "Momentum", "Volume", "Support/Resistance"]
    indicator_lines = "\n".join(
        f"  ✅ <b>{name}</b>: {val}"
        for name, val in zip(indicator_names, indicators)
    )

    return (
        f"🚀 <b>TRADE ALERT — All 4 Indicators Aligned</b>\n\n"
        f"📊 <b>Pair:</b> <code>{ticker}</code>\n"
        f"⏱️ <b>Timeframe:</b> {timeframe}\n"
        f"💰 <b>Price:</b> ${price:,.2f}\n"
        f"🕐 <b>Signal Time:</b> {signal_time}\n\n"
        f"📈 <b>Indicator Status:</b>\n"
        f"{indicator_lines}\n\n"
        f"📝 <b>Message:</b> {message}\n\n"
        f"🔔 <i>This is a confluence signal — consider entry.</i>\n"
        f"<code>Alarm #{alarm_id}</code>"
    )


# --- Telegram API ---
_telegram_app: Application | None = None


def get_telegram_app() -> Application:
    """Lazy-initialize the Telegram bot application."""
    global _telegram_app
    if _telegram_app is None:
        _telegram_app = Application.builder().token(config.telegram_bot_token).build()
        _register_handlers(_telegram_app)
    return _telegram_app


def _register_handlers(app: Application) -> None:
    """Register all command handlers."""
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("status", cmd_status))
    app.add_handler(CommandHandler("history", cmd_history))
    app.add_handler(CommandHandler("stats", cmd_stats))
    app.add_handler(CommandHandler("mute", cmd_mute))
    app.add_handler(CommandHandler("unmute", cmd_unmute))
    app.add_handler(CommandHandler("help", cmd_help))


async def send_telegram_alert(text: str) -> bool:
    """Send a message to the configured Telegram chat."""
    if config.is_muted:
        return False

    app = get_telegram_app()
    try:
        await app.bot.send_message(
            chat_id=config.telegram_chat_id,
            text=text,
            parse_mode="HTML",
        )
        return True
    except Exception:
        return False


# --- Command Handlers ---

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Welcome message."""
    await update.message.reply_text(
        "👋 <b>Welcome to your TradingView Alert Bot!</b>\n\n"
        "I receive signals when all 4 of your TradingView indicators align, "
        "and send you instant alerts here.\n\n"
        "<b>Commands:</b>\n"
        "  /status — Bot health & last alarm\n"
        "  /history — Recent alarms (add number, e.g. /history 10)\n"
        "  /stats — Alarm statistics\n"
        "  /mute — Pause notifications\n"
        "  /unmute — Resume notifications\n"
        "  /help — Show this help\n\n"
        "📡 <i>Make sure your TradingView alert webhook is configured to:</i>\n"
        f"<code>{config.render_external_url or 'YOUR_RENDER_URL'}/webhook/tradingview</code>",
        parse_mode="HTML",
    )


async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show bot status and uptime."""
    db = SessionLocal()
    try:
        uptime = get_uptime_seconds()
        alarms_today = get_alarms_today(db)
        last = get_last_alarm(db)
        muted = "🔇 MUTED" if config.is_muted else "🔊 Active"

        last_str = (
            last.created_at.strftime("%d.%m.%Y %H:%M UTC")
            if last
            else "No alarms yet"
        )

        hours = int(uptime // 3600)
        minutes = int((uptime % 3600) // 60)

        await update.message.reply_text(
            f"📊 <b>Bot Status:</b> {muted}\n"
            f"⏱️ <b>Uptime:</b> {hours}h {minutes}m\n"
            f"📈 <b>Alarms today:</b> {alarms_today}\n"
            f"🕐 <b>Last alarm:</b> {last_str}",
            parse_mode="HTML",
        )
    finally:
        db.close()


async def cmd_history(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show recent alarms."""
    db = SessionLocal()
    try:
        # Parse limit from args
        limit = 5
        if context.args:
            try:
                limit = min(int(context.args[0]), 20)
            except ValueError:
                pass

        total, alarms = get_recent_alarms(db, limit=limit)

        if not alarms:
            await update.message.reply_text("📭 No alarms recorded yet.")
            return

        lines = [f"📜 <b>Last {len(alarms)} alarms</b> (total: {total})\n"]
        for a in alarms:
            status = "✅" if a.telegram_sent else "❌"
            lines.append(
                f"{status} <b>#{a.id}</b> {a.ticker} @ ${a.price:,.2f} "
                f"({a.timeframe}) — {a.created_at.strftime('%d.%m %H:%M')}"
            )

        await update.message.reply_text("\n".join(lines), parse_mode="HTML")
    finally:
        db.close()


async def cmd_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show alarm statistics."""
    db = SessionLocal()
    try:
        today = get_alarms_today(db)
        total, _ = get_recent_alarms(db, limit=1)
        last = get_last_alarm(db)

        last_pair = last.ticker if last else "N/A"
        last_price = f"${last.price:,.2f}" if last else "N/A"

        await update.message.reply_text(
            f"📈 <b>Alarm Statistics</b>\n\n"
            f"📊 <b>Today:</b> {today}\n"
            f"📊 <b>Total:</b> {total}\n"
            f"💰 <b>Last pair:</b> {last_pair}\n"
            f"💰 <b>Last price:</b> {last_price}",
            parse_mode="HTML",
        )
    finally:
        db.close()


async def cmd_mute(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Pause notifications."""
    config.set_muted(True)
    db = SessionLocal()
    try:
        set_bot_state(db, "muted", "true")
    finally:
        db.close()
    await update.message.reply_text("🔇 <b>Notifications paused.</b>\nUse /unmute to resume.", parse_mode="HTML")


async def cmd_unmute(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Resume notifications."""
    config.set_muted(False)
    db = SessionLocal()
    try:
        set_bot_state(db, "muted", "false")
    finally:
        db.close()
    await update.message.reply_text("🔊 <b>Notifications resumed!</b>", parse_mode="HTML")


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show help."""
    await cmd_start(update, context)
