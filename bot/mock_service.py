"""Временная заглушка сервисного слоя.

Используется для тестирования Telegram-интерфейса
до подключения настоящего Backend и AI-модуля.
"""


QUESTIONS = [
    (
        "experience_level",
        "Какой у тебя сейчас уровень подготовки?"
    ),
    (
        "notes",
        "Что вызывает у тебя наибольшие трудности?"
    ),
]


async def collect_info(
    project_draft: dict,
    conversation_history: list[dict]
) -> dict:
    """Имитирует последовательный сбор информации."""

    user_messages = [
        item["content"]
        for item in conversation_history
        if item["role"] == "user"
    ]

    # Первое сообщение пользователя — описание проекта.
    # Остальные сообщения — ответы на вопросы.
    answers = user_messages[1:]

    collected_data = project_draft.copy()
    user_context = collected_data.get(
        "user_context", {}
    ).copy()

    for (field, _), answer in zip(QUESTIONS, answers):
        if answer.strip().casefold() == "не знаю":
            user_context[field] = None
        else:
            user_context[field] = answer

    collected_data["user_context"] = user_context

    if len(answers) < len(QUESTIONS):
        field, question = QUESTIONS[len(answers)]

        return {
            "status": "need_info",
            "message": question,
            "field": field,
            "collected_data": collected_data,
        }

    return {
        "status": "ready_for_confirmation",
        "message": (
            "Я собрал информацию о проекте. "
            "Проверь, всё ли верно."
        ),
        "collected_data": collected_data,
    }
