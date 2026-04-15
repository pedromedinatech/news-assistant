"""Entrypoint — initializes and runs the Telegram bot."""
import asyncio
import logging
import os
from pathlib import Path

import yaml
from dotenv import load_dotenv
from telegram.ext import Application, ApplicationBuilder, CommandHandler

from bot.handlers import briefing, error_handler, help_command, settings, start
from bot.scheduler import build_scheduler

load_dotenv()

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

CONFIG_PATH = Path("config/config.yaml")
CONFIG_EXAMPLE_PATH = Path("config/config.example.yaml")


def load_config() -> dict:
    path = CONFIG_PATH if CONFIG_PATH.exists() else CONFIG_EXAMPLE_PATH
    if not path.exists():
        logger.warning("No config.yaml or config.example.yaml found.")
        return {}
    if path == CONFIG_EXAMPLE_PATH:
        logger.warning("Using config.example.yaml. Copy and edit it as config/config.yaml.")
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


async def run() -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise RuntimeError(
            "TELEGRAM_BOT_TOKEN is not set. "
            "Copy .env.example to .env and add your token."
        )

    config = load_config()

    app = ApplicationBuilder().token(token).build()
    app.bot_data["config"] = config

    # Pre-seed chat_id from env so the scheduler works before the first /start
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")
    if chat_id:
        app.bot_data["chat_id"] = int(chat_id)

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("briefing", briefing))
    app.add_handler(CommandHandler("settings", settings))
    app.add_handler(CommandHandler("help", help_command))
    app.add_error_handler(error_handler)

    async with app:
        if config.get("briefing", {}).get("auto", False):
            scheduler = build_scheduler(app)
            scheduler.start()
            app.bot_data["scheduler"] = scheduler
        else:
            logger.info("Auto-briefing disabled. Use /briefing to get a briefing on demand.")

        logger.info("Bot started. Waiting for messages...")
        await app.start()
        await app.updater.start_polling()
        await asyncio.Event().wait()  # run until interrupted


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
