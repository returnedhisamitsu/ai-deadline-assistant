"""Календарные сроки, которые можно однозначно вычислить без модели."""

import re
from calendar import monthrange
from datetime import date, timedelta


def parse_deadline(text: str, today: date) -> date | None:
    """None означает, что ответ требует разбора естественного языка."""
    value = " ".join(text.lower().strip(" .!").split())
    offsets = {"сегодня": 0, "завтра": 1, "послезавтра": 2}
    if value in offsets:
        return today + timedelta(days=offsets[value])

    match = re.fullmatch(r"(?:через |за |на )?(?:(\d+|один|одну|одна|два|две|три) )?"
                         r"(день|дня|дней|недел[яюи]|недель|месяц(?:а|ев)?|год[аы]?|лет)", value)
    try:
        if re.fullmatch(r"\d{4}-\d{1,2}-\d{1,2}", value):
            return date(*map(int, value.split("-")))
        if re.fullmatch(r"\d{1,2}\.\d{1,2}\.\d{4}", value):
            return date(*map(int, reversed(value.split("."))))
        if not match:
            return None
        number, unit = match.groups()
        if not number and unit not in ("день", "неделя", "неделю", "месяц", "год"):
            return None
        words = {"один": 1, "одну": 1, "одна": 1, "два": 2, "две": 2, "три": 3}
        count = int(number) if number and number.isdecimal() else words.get(number, 1)
        if count < 1:
            raise ValueError
        if unit.startswith("д"):
            return today + timedelta(days=count)
        if unit.startswith("недел"):
            return today + timedelta(weeks=count)
        months = count if unit.startswith("месяц") else count * 12
        year, month = divmod(today.year * 12 + today.month - 1 + months, 12)
        day = min(today.day, monthrange(year, month + 1)[1])
        return date(year, month + 1, day)
    except (OverflowError, ValueError):
        raise ValueError("Проверь срок. Можно написать «через год» или «через 2 недели».") from None
