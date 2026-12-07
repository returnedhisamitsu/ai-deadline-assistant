"""Настройки приложения.

Сюда будут вынесены токены, параметры API и путь к базе данных.
Секретные значения читаются из переменных окружения, а не хранятся в коде.
"""

import os
from pathlib import Path

from dotenv import load_dotenv


# Корневая папка проекта
BASE_DIR = Path(__file__).resolve().parent

# Загрузка переменных окружения из файла .env
load_dotenv(BASE_DIR / ".env")


def get_telegram_bot_token() -> str:
    """Возвращает токен Telegram-бота."""

    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()

    if not token:
        raise RuntimeError(
            "TELEGRAM_BOT_TOKEN не указан. Проверьте файл .env."
        )

    return token
