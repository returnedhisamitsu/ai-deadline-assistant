"""Настройки приложения.

Сюда будут вынесены токены, параметры API и путь к базе данных.
Секретные значения читаются из переменных окружения, а не хранятся в коде.
"""

import os
from pathlib import Path
from urllib.parse import urlparse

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


def get_mini_app_url() -> str | None:
    """Возвращает HTTPS-адрес Mini App, если он настроен."""

    url = os.getenv("MINI_APP_URL", "").strip()

    if not url:
        return None

    try:
        parsed_url = urlparse(url)

        if parsed_url.scheme != "https" or not parsed_url.hostname:
            return None

    except ValueError:
        return None

    return url