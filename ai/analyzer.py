"""Сбор недостающей информации и анализ задания через AI API."""

import json
from datetime import date
from typing import Any
from groq import Groq
from ai.schemas import ANALYSIS_SCHEMA, CONVERSATION_SCHEMA
from pydantic import BaseModel
from ai.models import ConversationResponse, AnalysisResponse


def _json_default(value: Any) -> Any:
    """Преобразует дополнительные типы данных в JSON-совместимый формат."""

    if hasattr(value, "model_dump"):  # Pydantic v2
        return value.model_dump(mode="json")

    if hasattr(value, "dict"):  # Pydantic v1
        return value.dict()

    if hasattr(value, "isoformat"):  # валидация от date и других нестандартных совместимых структур
        return value.isoformat()

    raise TypeError(
        f"Тип {type(value).__name__} не поддерживает JSON-сериализацию."
    )


def _serialize_data(data: Any) -> str:
    """Преобразует данные проекта в JSON-строку."""

    return json.dumps(
        data,
        ensure_ascii=False,
        indent=4,
        default=_json_default  # передаем функцию в дамп, для обработки нестандартных вводных
    )


def _request_structured_response(
    client: Groq,
    model: str,
    messages: list[dict[str, str]],
    schema_name: str,
    schema: dict[str, Any],
    response_model: type[BaseModel]
) -> dict[str, Any]:
    """Отправляет запрос к Groq и возвращает JSON-ответ."""

    response = client.chat.completions.create(
        model=model,
        messages=messages,
        response_format={
            "type": "json_schema",
            "json_schema": {
                "name": schema_name,
                "strict": True,
                "schema": schema
            }
        }
    )

    if not response.choices:
        raise RuntimeError("Groq вернул пустой список ответов.")

    content = response.choices[0].message.content

    if not content:
        raise RuntimeError("Groq вернул пустое содержимое ответа.")

    try:
        result = json.loads(content)
    except json.JSONDecodeError as error:
        raise ValueError("Не удалось разобрать JSON-ответ Groq.") from error

    validated_result = response_model.model_validate(result)

    return validated_result.model_dump(mode="json")


def generate_conversation_response(
    client: Groq,
    model: str,
    system_prompt: str,
    project_draft: Any,
    conversation_history: list[dict[str, str]]
) -> dict[str, Any]:
    """Анализирует диалог и возвращает результат сбора информации."""

    project_context = _serialize_data(project_draft)

    full_system_prompt = (
        f"{system_prompt}\n\n"
        f"Сегодня {date.today().isoformat()}. Дедлайн не может быть в прошлом.\n"
        f"ТЕКУЩИЕ ДАННЫЕ ПРОЕКТА:\n{project_context}"
    )

    messages = [
        {
            "role": "system",
            "content": full_system_prompt
        },
        *conversation_history
    ]

    return _request_structured_response(
        client=client,
        model=model,
        messages=messages,
        schema_name="conversation_response",
        schema=CONVERSATION_SCHEMA,
        response_model=ConversationResponse
    )


def generate_project_plan(
    client: Groq,
    model: str,
    system_prompt: str,
    project_data: Any
) -> dict[str, Any]:
    """Формирует итоговый план выполнения проекта."""

    project_context = _serialize_data(project_data)

    messages = [
        {
            "role": "system",
            "content": system_prompt
        },
        {
            "role": "user",
            "content": (
                "Сформируй план выполнения проекта "
                "на основе следующих данных:\n"
                f"{project_context}"
            )
        }
    ]

    return _request_structured_response(
        client=client,
        model=model,
        messages=messages,
        schema_name="analysis_result",
        schema=ANALYSIS_SCHEMA,
        response_model=AnalysisResponse
    )
