from contextlib import AsyncExitStack
import asyncio
import logging

from aiogram import Bot, Dispatcher

from bot.handlers import router
from web_server import run_mini_app
from config import get_mini_app_url, get_telegram_bot_token
from database import init_database


async def main() -> None:
    """Инициализация и запуск приложения."""

    logging.basicConfig(level=logging.INFO)

    # Подготавливаем базу до того, как бот начнёт принимать сообщения.
    init_database()

    bot = Bot(token=get_telegram_bot_token())
    dp = Dispatcher()
    dp.include_router(router)

    async with AsyncExitStack() as stack:
        if get_mini_app_url():
            await stack.enter_async_context(run_mini_app())
            logging.info("Сервер Mini App запущен")

        logging.info("AI Deadline Assistant запущен")
        await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())