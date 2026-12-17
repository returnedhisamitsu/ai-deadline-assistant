import asyncio
import logging

from aiogram import Bot, Dispatcher

from bot.handlers import router
from config import get_telegram_bot_token
from database import init_database


async def main() -> None:
    """Инициализация и запуск приложения."""

    logging.basicConfig(level=logging.INFO)

    # Подготавливаем базу до того, как бот начнёт принимать сообщения.
    init_database()

    bot = Bot(token=get_telegram_bot_token())
    dp = Dispatcher()
    dp.include_router(router)

    logging.info("AI Deadline Assistant запущен")

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())