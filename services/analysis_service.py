"""Генерация и повторное чтение исходного плана проекта."""

import asyncio
import json
import logging
import sqlite3
from functools import lru_cache

from groq import APIStatusError, GroqError

import database
from ai.integration import AIIntegration
from ai.models import AnalysisResponse
from services.task_service import save_ai_tasks

logger = logging.getLogger(__name__)
_active: set[tuple[int, int]] = set()


class AnalysisError(Exception):
    """Сообщение, которое можно показать пользователю."""


class AnalysisBusy(AnalysisError):
    """Для проекта уже выполняется запрос."""


@lru_cache(maxsize=1)
def _client() -> AIIntegration:
    try:
        return AIIntegration()
    except (ValueError, GroqError) as exc:
        raise AnalysisError("Проверь настройки AI с администратором бота.") from exc


def _analyze(user_id: int, project_id: int) -> dict:
    project = database.get_project_for_user(project_id, user_id)
    if project is None:
        raise AnalysisError("Проект не найден или недоступен.")

    cached = database.get_project_analysis(project_id, user_id)
    if cached is not None:
        return AnalysisResponse.model_validate_json(cached).model_dump(mode="json")
    if database.get_tasks_by_project(project_id):
        raise AnalysisError("В проекте уже есть задачи. Открой их через «Мои проекты».")

    data = project.model_dump(mode="json", exclude={"id", "user_id", "status"})
    if project.user_context:
        try:
            data["user_context"] = json.loads(project.user_context)
        except json.JSONDecodeError:
            # У старых проектов контекст мог быть обычным текстом.
            data["user_context"] = {"notes": project.user_context}

    result = AnalysisResponse.model_validate(_client().generate_plan(data))
    if not result.summary.strip():
        raise ValueError("Пустое описание анализа")
    try:
        save_ai_tasks(project_id, result.tasks, user_id=user_id,
                      analysis_json=result.model_dump_json())
    except database.AnalysisConflict:
        # Другой процесс мог записать результат во время запроса к Groq.
        cached = database.get_project_analysis(project_id, user_id)
        if cached is None:
            raise AnalysisError("Проект изменился или уже содержит задачи. Открой меню.")
        return AnalysisResponse.model_validate_json(cached).model_dump(mode="json")
    return result.model_dump(mode="json")


async def analyze_project(user_id: int, project_id: int) -> dict:
    key = (user_id, project_id)
    if key in _active:
        raise AnalysisBusy("Анализ уже выполняется. Дождись результата.")
    _active.add(key)
    try:
        return await asyncio.to_thread(_analyze, user_id, project_id)
    except sqlite3.Error as exc:
        logger.warning("Ошибка SQLite при анализе: %s", type(exc).__name__)
        raise AnalysisError("Не удалось прочитать или сохранить план. Повтори через /retry.") from exc
    except (GroqError, ValueError, RuntimeError) as exc:
        logger.warning("Ошибка генерации задач: %s", type(exc).__name__)
        if isinstance(exc, APIStatusError) and exc.status_code in (401, 403, 404):
            raise AnalysisError("Проверь доступ к модели с администратором бота.") from exc
        raise AnalysisError("Не удалось получить корректный план. Повтори через /retry.") from exc
    finally:
        _active.discard(key)
