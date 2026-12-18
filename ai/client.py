"""Подключение к выбранному AI API."""

import os

from dotenv import load_dotenv
from groq import Groq


def create_groq_client() -> Groq:
    """Создаёт и возвращает клиент Groq API."""

    load_dotenv()
    api_key = os.getenv("AI_API_KEY")

    if not api_key:
        raise ValueError("AI_API_KEY не найден. Проверь файл .env")

    client = Groq(api_key=api_key, timeout=30.0, max_retries=1)

    return client
