"""Опрос через Groq и редактирование черновика в памяти."""

import asyncio
from copy import deepcopy
from datetime import date
from functools import lru_cache
from typing import Any

from ai.integration import AIIntegration
from ai.models import CollectedProjectData, ConversationResponse


@lru_cache(maxsize=1)
def _get_ai() -> AIIntegration:
    return AIIntegration()


def _validate_draft(data: dict[str, Any]) -> dict[str, Any]:
    draft = CollectedProjectData.model_validate(data)
    if not draft.title or not draft.title.strip() or len(draft.title) > 100:
        raise ValueError("Название должно содержать от 1 до 100 символов.")
    if not draft.description or not draft.description.strip() or len(draft.description) > 1500:
        raise ValueError("Описание должно содержать от 1 до 1500 символов.")
    if draft.deadline is not None:
        try:
            draft.deadline = date.fromisoformat(draft.deadline).isoformat()
        except ValueError:
            raise ValueError("Укажи дату в формате ГГГГ-ММ-ДД.") from None
    if draft.daily_available_minutes and draft.daily_available_minutes > 1440:
        raise ValueError("В сутках только 1440 минут.")
    days = draft.available_weekdays or []
    if len(set(days)) != len(days):
        raise ValueError("Укажи каждый день недели только один раз.")
    return draft.model_dump(mode="json")


def merge_draft(current: dict[str, Any], changes: CollectedProjectData) -> dict[str, Any]:
    """В ответе AI null сохраняет прежнее значение, а [] очищает список."""
    merged = changes.model_dump()
    for key, value in current.items():
        if key == "user_context":
            for field, previous in value.items():
                if merged[key].get(field) is None:
                    merged[key][field] = previous
        elif merged.get(key) is None:
            merged[key] = value
    return _validate_draft(merged)


def _collect_sync(draft: dict[str, Any], history: list[dict[str, str]]) -> dict[str, Any]:
    response = ConversationResponse.model_validate(
        _get_ai().collect_project_info(draft, history)
    )
    if response.status == "need_info":
        if not response.field or not response.message.strip() or len(response.message) > 4000:
            raise ValueError("Некорректный вопрос AI")
    elif response.field is not None:
        raise ValueError("При подтверждении поле вопроса должно быть пустым")

    result = response.model_dump()
    result["collected_data"] = merge_draft(draft, response.collected_data)
    return result


async def collect_info(
    project_draft: dict[str, Any], conversation_history: list[dict[str, str]]
) -> dict[str, Any]:
    return await asyncio.to_thread(_collect_sync, project_draft, conversation_history)


def update_draft(project_draft: dict[str, Any], field: str, value: str) -> dict[str, Any]:
    """Явная правка пользователя может очистить значение в отличие от null от AI."""
    draft = deepcopy(project_draft)
    unknown = value.casefold() == "не знаю"
    if field in ("title", "description"):
        draft[field] = value
    elif field in ("experience_level", "notes"):
        draft["user_context"][field] = None if unknown else value
    elif field == "skills":
        skills = [item.strip() for item in value.split(",") if item.strip()]
        if not skills:
            raise ValueError("Перечисли навыки через запятую.")
        draft["user_context"]["skills"] = [] if unknown else skills
    elif field == "deadline":
        draft[field] = None if unknown else value
    elif field == "daily_available_minutes":
        if not value.isdecimal() or not 1 <= int(value) <= 1440:
            raise ValueError("Укажи количество минут от 1 до 1440.")
        draft[field] = int(value)
    elif field == "available_weekdays":
        days = value.replace(",", " ").split()
        if not days or any(len(day) != 1 or day not in "1234567" for day in days):
            raise ValueError("Укажи дни числами от 1 до 7, например 1, 3, 5.")
        draft[field] = [int(day) for day in days]
    else:
        raise ValueError("Неизвестное поле проекта.")
    return _validate_draft(draft)
