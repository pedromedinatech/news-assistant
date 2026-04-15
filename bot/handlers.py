"""Telegram command handlers."""
import logging
import os

from telegram import Update
from telegram.ext import ContextTypes

from bot.state import get_days_since_last_briefing, load_state, record_briefing
from pipeline.curator import curate
from pipeline.fetcher import fetch_all
from pipeline.writer import write_briefing

logger = logging.getLogger(__name__)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /start — greet the user and store their chat_id for the scheduler."""
    user = update.effective_user
    context.bot_data["chat_id"] = update.effective_chat.id
    await update.message.reply_text(
        f"Hi, {user.first_name}. I'm your personal news assistant.\n\n"
        "Every morning I send you a briefing with the 5 most relevant news stories "
        "based on your interests — less than 2 minutes of reading.\n\n"
        "Available commands:\n"
        "/briefing — generate a briefing right now\n"
        "/settings — show your current configuration\n"
        "/help — show this help message"
    )


async def briefing(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /briefing [optional query] — run the full pipeline and send the result."""
    config = context.bot_data.get("config", {})
    tavily_key = os.environ.get("TAVILY_API_KEY", "")
    anthropic_key = os.environ.get("ANTHROPIC_API_KEY", "")

    custom_query = " ".join(context.args).strip() if context.args else None

    state = load_state()
    days_back = get_days_since_last_briefing(state)

    if custom_query:
        await update.message.reply_text(f'Fetching news about "{custom_query}"...')
    else:
        period = "last 24 hours" if days_back == 1 else f"last {days_back} days"
        await update.message.reply_text(f"Fetching news from the {period}...")

    articles = fetch_all(config, tavily_key, days_back=days_back, custom_query=custom_query)
    if not articles:
        await update.message.reply_text("No articles found. Check your config.yaml and API keys.")
        return

    await update.message.reply_text("Selecting the most relevant stories...")
    selected = curate(articles, config, anthropic_key, custom_query=custom_query)

    await update.message.reply_text("Writing your briefing...")
    text = write_briefing(selected, config, anthropic_key)

    record_briefing(state)
    await update.message.reply_text(text)


async def settings(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /settings — show current config."""
    config = context.bot_data.get("config")
    if not config:
        await update.message.reply_text("No configuration loaded.")
        return

    user_cfg = config.get("user", {})
    briefing_cfg = config.get("briefing", {})
    interests = config.get("interests", {})
    topics = "\n  · ".join(interests.get("topics", []))
    sources = interests.get("custom_sources", [])
    sources_text = "\n  · ".join(sources) if sources else "—"

    text = (
        f"*Current configuration*\n\n"
        f"Name: {user_cfg.get('name', '—')}\n"
        f"Language: {user_cfg.get('language', '—')}\n"
        f"Briefing time: {briefing_cfg.get('schedule', '—')} "
        f"({briefing_cfg.get('timezone', '—')})\n"
        f"Stories per briefing: {briefing_cfg.get('max_stories', 5)}\n\n"
        f"Topics of interest:\n  · {topics}\n\n"
        f"Custom sources:\n  · {sources_text}"
    )
    await update.message.reply_text(text, parse_mode="Markdown")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /help."""
    await update.message.reply_text(
        "Available commands:\n\n"
        "/briefing — generate a briefing right now\n"
        "/settings — show your current configuration\n"
        "/help — show this help message"
    )


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Log errors."""
    logger.error("Error processing update: %s", context.error, exc_info=context.error)
