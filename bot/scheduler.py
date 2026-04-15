"""Daily briefing scheduler using APScheduler."""
import logging
import os

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from telegram.ext import Application

from pipeline.curator import curate
from pipeline.fetcher import fetch_all
from pipeline.writer import write_briefing

logger = logging.getLogger(__name__)


async def send_scheduled_briefing(app: Application) -> None:
    """Fetch, curate, and send the daily briefing to the configured chat."""
    config = app.bot_data.get("config", {})
    chat_id = app.bot_data.get("chat_id")

    if not chat_id:
        logger.warning("No chat_id stored yet — skipping scheduled briefing.")
        return

    tavily_key = os.environ.get("TAVILY_API_KEY", "")
    anthropic_key = os.environ.get("ANTHROPIC_API_KEY", "")

    logger.info("Running scheduled briefing for chat_id %s", chat_id)

    try:
        articles = fetch_all(config, tavily_key)
        if not articles:
            await app.bot.send_message(chat_id=chat_id, text="No news found for today's briefing.")
            return

        selected = curate(articles, config, anthropic_key)
        text = write_briefing(selected, config, anthropic_key)
        await app.bot.send_message(chat_id=chat_id, text=text)
        logger.info("Scheduled briefing sent successfully.")
    except Exception:
        logger.exception("Error sending scheduled briefing")


def build_scheduler(app: Application) -> AsyncIOScheduler:
    """Create and configure the APScheduler instance."""
    config = app.bot_data.get("config", {})
    briefing_cfg = config.get("briefing", {})

    schedule_time = briefing_cfg.get("schedule", "08:00")
    timezone = briefing_cfg.get("timezone", "Europe/Madrid")

    hour, minute = schedule_time.split(":")

    scheduler = AsyncIOScheduler(timezone=timezone)
    scheduler.add_job(
        send_scheduled_briefing,
        trigger=CronTrigger(hour=int(hour), minute=int(minute), timezone=timezone),
        args=[app],
        id="daily_briefing",
        replace_existing=True,
    )

    logger.info("Scheduler configured: daily briefing at %s (%s)", schedule_time, timezone)
    return scheduler
