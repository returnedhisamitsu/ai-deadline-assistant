"""Преобразование дневного лимита в целые минуты."""

import re
from decimal import Decimal

from models import MINUTES_PER_DAY


def parse_daily_limit(text: str) -> int:
    """Без единиц измерения пользователь вводит часы."""
    value = text.strip().lower().replace(",", ".")
    minutes = None
    if match := re.fullmatch(r"(\d{1,2}):([0-5]\d)", value):
        minutes = int(match[1]) * 60 + int(match[2])
    elif match := re.fullmatch(r"(\d{1,4})\s*(?:м|мин\.?|минут[аы]?)", value):
        minutes = int(match[1])
    elif match := re.fullmatch(
        r"(\d{1,2})\s*(?:ч\.?|час(?:а|ов)?)\s*([0-5]?\d)\s*(?:м|мин\.?|минут[аы]?)?", value
    ):
        minutes = int(match[1]) * 60 + int(match[2])
    elif match := re.fullmatch(r"(\d{1,2}(?:\.\d{1,2})?)\s*(?:ч\.?|час(?:а|ов)?)?", value):
        total = Decimal(match[1]) * 60
        if total == int(total):
            minutes = int(total)

    if minutes is None:
        raise ValueError("Введи длительность, например «6 часов», «5:30» или «330 мин».")
    if not 1 <= minutes <= MINUTES_PER_DAY:
        raise ValueError("Можно выделить от 1 минуты до 24 часов в день.")
    return minutes
