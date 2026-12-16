"""Точка взаимодействия AI-модуля с основным Backend."""

import os
from dotenv import load_dotenv

from typing import Any

from groq import Groq

from ai.analyzer import (
    generate_conversation_response,
    generate_project_plan
)

from ai.prompts import (
    CONVERSATION_SYSTEM_PROMPT,
    ANALYSIS_SYSTEM_PROMPT
)

from ai.client import create_groq_client


class AIIntegration:
    """Интерфейс взаимодействия основного Backend с AI-модулем."""

    def __init__(self, client: Groq | None = None) -> None:
        load_dotenv()

        model = os.getenv("AI_MODEL")

        if not model:
            raise ValueError("AI_MODEL не найден в .env")

        self._model = model

        self._client = (
            client if client is not None
            else create_groq_client()
        )

        self._conversation_system_prompt = CONVERSATION_SYSTEM_PROMPT
        self._analysis_system_prompt = ANALYSIS_SYSTEM_PROMPT

    def collect_project_info(
        self,
        project_draft: Any,
        conversation_history: list[dict[str, str]]
    ) -> dict[str, Any]:
        """Собирает недостающую информацию о проекте."""

        return generate_conversation_response(
            client=self._client,
            model=self._model,
            system_prompt=self._conversation_system_prompt,
            project_draft=project_draft,
            conversation_history=conversation_history
        )

    def generate_plan(
        self,
        project_data: Any
    ) -> dict[str, Any]:
        """Генерирует план выполнения проекта."""

        return generate_project_plan(
            client=self._client,
            model=self._model,
            system_prompt=self._analysis_system_prompt,
            project_data=project_data
        )