"""Управление диалогом, хранением черновика и запросами к Groq."""

import asyncio
import logging
import json
import sqlite3
from copy import deepcopy
from datetime import date
from functools import lru_cache, wraps
from typing import Any

from groq import APIStatusError, GroqError

from models import Project
from pydantic import ValidationError
from services import draft_service as drafts
from services.deadline import parse_deadline
from ai.integration import AIIntegration
from ai.models import CollectedProjectData, ConversationResponse

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _get_ai() -> AIIntegration:
    try:
        return AIIntegration()
    except (ValueError, GroqError) as exc:
        raise AIConfigurationError("AI не настроен. Сообщи администратору бота.") from exc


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
    # В старых черновиках отсутствующие поля могут не иметь даже ключа.
    draft = deepcopy(project_draft)
    if draft.get("user_context") is None:
        draft["user_context"] = {}
    unknown = value.casefold() == "не знаю"
    # Остальные поля могут ещё требовать исправления при подтверждении.
    if field in ("title", "description"):
        limit = 100 if field == "title" else 1500
        if not value.strip() or len(value) > limit:
            raise ValueError(f"Введи от 1 до {limit} символов.")
        draft[field] = value
    elif field in ("experience_level", "notes"):
        draft["user_context"][field] = None if unknown else value
    elif field == "skills":
        skills = [item.strip() for item in value.split(",") if item.strip()]
        if not skills:
            raise ValueError("Перечисли навыки через запятую.")
        draft["user_context"]["skills"] = [] if unknown else skills
    elif field == "deadline":
        if unknown:
            raise ValueError("Для расписания необходим дедлайн.")
        deadline = parse_deadline(value, date.today())
        if deadline is None or deadline < date.today():
            raise ValueError("Выбери сегодня или будущий день, например «через год».")
        draft[field] = deadline.isoformat()
    elif field == "daily_available_minutes":
        if not value.isdecimal() or not 1 <= int(value) <= 1440:
            raise ValueError("Укажи количество минут от 1 до 1440.")
        draft[field] = int(value)
    elif field == "available_weekdays":
        days = value.replace(",", " ").split()
        if not days or any(len(day) != 1 or day not in "1234567" for day in days):
            raise ValueError("Укажи дни числами от 1 до 7, например 1, 3, 5.")
        if len(set(days)) != len(days):
            raise ValueError("Укажи каждый день недели только один раз.")
        draft[field] = [int(day) for day in days]
    else:
        raise ValueError("Неизвестное поле проекта.")
    return draft


class ConversationError(Exception):
    """Сообщение об ошибке, которое можно показать пользователю."""


class RetryNeeded(ConversationError):
    """Ввод уже сохранён, повторно записывать его не нужно."""


class ConversationBusy(ConversationError):
    """Другой запрос пользователя уже выполняется."""


class DraftNotFound(ConversationError):
    """Черновик устарел или принадлежит другому пользователю."""


class StorageError(ConversationError):
    """Ошибка чтения или записи черновика."""


class AIConfigurationError(ConversationError):
    """Повтор запроса без изменения настроек не поможет."""


class AIRequestError(RetryNeeded):
    """Временная ошибка AI или некорректный ответ."""


# Проверка и добавление выполняются без await в одном цикле событий.
_active_users: dict[int, object] = {}


def _exclusive(operation):
    @wraps(operation)
    async def run(user_id: int, *args, **kwargs):
        if user_id in _active_users:
            raise ConversationBusy("Предыдущий запрос ещё выполняется. Дождись ответа.")
        token = object()
        _active_users[user_id] = token
        try:
            return await operation(user_id, *args, **kwargs)
        finally:
            if _active_users.get(user_id) is token:
                del _active_users[user_id]
    return run


async def _storage(operation, *args):
    try:
        return await asyncio.to_thread(operation, *args)
    except (sqlite3.Error, ValueError) as exc:
        logger.warning("Ошибка хранилища %s (%s)", getattr(operation, "__name__", "storage"), type(exc).__name__)
        raise StorageError("Не удалось открыть или сохранить черновик. Попробуй через /menu.") from exc


async def _load(user_id: int, draft_id: int) -> dict:
    saved = await _storage(drafts.restore_draft, user_id)
    if not saved or saved["draft_id"] != draft_id:
        raise DraftNotFound("Черновик недоступен. Открой /menu.")
    return saved


@_exclusive
async def open_dialog(user_id: int) -> dict:
    return await _open_dialog(user_id)


async def _open_dialog(user_id: int) -> dict:
    """Возвращает состояние опроса без передачи истории интерфейсу."""
    saved = await _storage(drafts.restore_draft, user_id)
    if not saved:
        draft = await _storage(drafts.create_draft, user_id)
        return {"draft_id": draft.id, "status": "title"}
    result = {"draft_id": saved["draft_id"]}
    data = saved["project_draft"]
    history = saved["conversation_history"]
    if saved["status"] == "ready_for_confirmation":
        return dict(result, status="ready_for_confirmation", collected_data=data)
    if not data.get("title"):
        return dict(result, status="title")
    if not data.get("description"):
        return dict(result, status="description")
    if history and history[-1]["role"] == "assistant":
        return dict(result, status="need_info", message=history[-1]["content"],
                    field=data.get("_question_field", "answer"))
    return dict(result, status="retry")


@_exclusive
async def set_title(user_id: int, draft_id: int, title: str) -> None:
    saved = await _load(user_id, draft_id)
    if saved["project_draft"].get("title") or not 0 < len(title.strip()) <= 100:
        raise ConversationError("Проверь название или открой черновик через /menu.")
    await _storage(drafts.update_draft, draft_id, user_id, {"title": title.strip()})


async def _resolve_deadline(data: dict, value: str) -> str:
    deadline = parse_deadline(value, date.today())
    if deadline is not None:
        return deadline.isoformat()
    if value.casefold() == "не знаю":
        raise ValueError("Какой срок взять за ориентир? Например, «через месяц».")
    # Убираем прежний срок, чтобы модель не вернула null для неизменённой даты.
    history = [{"role": "assistant", "content": "Когда хочешь закончить проект?"},
               {"role": "user", "content": value}]
    try:
        result = await collect_info({**data, "deadline": None}, history)
    except (GroqError, RuntimeError, ValueError) as exc:
        raise ConversationError("Не удалось уточнить дату. Попробуй «через год» или «15.06.2028».") from exc
    deadline = result["collected_data"]["deadline"]
    if not deadline or result["field"] == "deadline":
        raise ValueError("Уточни, к какому дню закончить. Например, «через две недели».")
    return deadline


@_exclusive
async def edit_field(user_id: int, draft_id: int, field: str, value: str) -> dict:
    saved = await _load(user_id, draft_id)
    if saved["status"] != "ready_for_confirmation":
        raise ConversationError("Опрос ещё не завершён. Открой /menu.")
    try:
        if field == "deadline":
            value = await _resolve_deadline(saved["project_draft"], value)
        updated = update_draft(saved["project_draft"], field, value)
    except ValueError as exc:
        raise ConversationError(str(exc)) from exc
    await _storage(drafts.update_draft, draft_id, user_id, updated)
    return updated


async def cancel_dialog(user_id: int, draft_id: int) -> None:
    # Отмена доступна даже во время вызова AI. Запись проверяет владельца и ID.
    token = _active_users.get(user_id)
    deleted = await _storage(drafts.cancel_draft, draft_id, user_id)
    if deleted and token is not None and _active_users.get(user_id) is token:
        del _active_users[user_id]


@_exclusive
async def process_user_message(user_id: int, draft_id: int, text: str | None = None) -> dict:
    """Сохраняет ввод, запрашивает AI и фиксирует ответ. Без текста повторяет запрос."""
    saved = await _load(user_id, draft_id)
    if saved["status"] == "ready_for_confirmation":
        return {"status": saved["status"], "collected_data": saved["project_draft"]}
    history = saved["conversation_history"]
    pending = history and history[-1]["role"] == "user"
    if text is not None:
        if pending:
            raise RetryNeeded("Предыдущий ответ уже записан. Продолжи через /retry.")
        draft = saved["project_draft"]
        if not draft.get("title") or not text.strip():
            raise ConversationError("Нужны название и непустой ответ.")
        if draft.get("_question_field") == "deadline":
            try:
                deadline = parse_deadline(text, date.today())
            except ValueError as exc:
                raise ConversationError(str(exc)) from exc
            if deadline is not None:
                if deadline < date.today():
                    raise ConversationError("Эта дата уже прошла. Когда хочешь закончить?")
                draft["deadline"] = deadline.isoformat()
        draft.pop("_question_field", None)
        if not draft.get("description"):
            draft["description"] = text.strip()
        await _storage(drafts.save_dialog_step, draft_id, user_id, draft,
                       [{"role": "user", "content": text.strip()}], "collecting")
    elif not pending:
        return await _open_dialog(user_id)

    token = _active_users.get(user_id)
    saved = await _load(user_id, draft_id)
    try:
        result = await collect_info(saved["project_draft"], saved["conversation_history"])
    except (GroqError, ValueError, RuntimeError) as exc:
        logger.warning("Ошибка опроса AI (%s)", type(exc).__name__)
        if isinstance(exc, APIStatusError) and exc.status_code in (401, 403, 404):
            raise AIConfigurationError("Проверьте доступ к модели с администратором бота.") from exc
        raise AIRequestError("Ответ записан. Введи /retry для повтора или /cancel для отмены.") from exc

    if token is None or _active_users.get(user_id) is not token:
        raise DraftNotFound("Опрос отменён.")
    stored = dict(result["collected_data"])
    if result["status"] == "need_info":
        stored["_question_field"] = result["field"]
    reply = result["message"].strip() or "Проверь данные проекта."
    await _storage(drafts.save_dialog_step, draft_id, user_id, stored,
                   [{"role": "assistant", "content": reply}], result["status"])
    return result


REQUIRED_FIELD_QUESTIONS = {
    "title": "Укажи название проекта.",
    "description": "Опиши задание.",
    "deadline": "Когда хочешь закончить проект? Например, «через год» или «через две недели».",
    "daily_available_minutes": "Сколько минут в день ты готов заниматься? Введи число от 1 до 1440.",
    "available_weekdays": "В какие дни ты можешь заниматься? Введи числа от 1 до 7 через запятую (Пн = 1).",
}


class RequiredFieldError(ConversationError):
    def __init__(self, field: str, data: dict):
        self.field = field
        self.data = data
        super().__init__(REQUIRED_FIELD_QUESTIONS[field])


@_exclusive
async def confirm_project(user_id: int, draft_id: int) -> Project:
    """Проверяет актуальный черновик и атомарно создаёт проект."""
    saved = await _load(user_id, draft_id)
    if saved["status"] != "ready_for_confirmation":
        raise ConversationError("Сначала заверши опрос.")
    data = saved["project_draft"]
    for field in REQUIRED_FIELD_QUESTIONS:
        value = data.get(field)
        if not value or isinstance(value, str) and not value.strip():
            raise RequiredFieldError(field, data)
    try:
        project = Project(
            id=0, user_id=user_id,
            **{field: data[field] for field in REQUIRED_FIELD_QUESTIONS},
            domain=data.get("domain"),
            user_context=json.dumps(data.get("user_context") or {}, ensure_ascii=False),
        )
    except ValidationError as exc:
        for error in exc.errors():
            field = error["loc"][0]
            if field in REQUIRED_FIELD_QUESTIONS:
                raise RequiredFieldError(field, data) from exc
        raise ConversationError("Проверь данные проекта.") from exc
    if project.deadline < date.today():
        raise RequiredFieldError("deadline", data)
    if project.daily_available_minutes > 1440:
        raise RequiredFieldError("daily_available_minutes", data)
    return await _storage(drafts.confirm_draft, draft_id, user_id)
