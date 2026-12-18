"""Запуск анализа и отображение его результата в Telegram."""

from aiogram import Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from bot.keyboards import (
    get_back_menu,
    get_analysis_menu,
)
from services.analysis_service import AnalysisBusy, AnalysisError, analyze_project
from bot.states import ProjectCreation

from .utils import send_prompt


router = Router(name="analysis")


DIFFICULTY_LABELS = {
    "easy": "Низкая",
    "medium": "Средняя",
    "hard": "Высокая",
}

PRIORITY_LABELS = {
    "low": "Низкий",
    "medium": "Средний",
    "high": "Высокий",
}


def format_duration(minutes: int) -> str:
    """Преобразует минуты в удобный формат."""

    hours, remaining = divmod(minutes, 60)

    if hours and remaining:
        return f"{hours} ч {remaining} мин"

    if hours:
        return f"{hours} ч"

    return f"{remaining} мин"


def format_analysis(result: dict) -> str:
    """Формирует текст анализа."""

    tasks = sorted(
        result["tasks"],
        key=lambda task: task["order"]
    )

    total_minutes = sum(
        task["estimated_minutes"]
        for task in tasks
    )

    difficulty = DIFFICULTY_LABELS.get(
        result["difficulty"],
        result["difficulty"]
    )

    lines = [
        "📊 Результат анализа проекта",
        "",
        result["summary"],
        "",
        f"Сложность: {difficulty}",
        f"Количество подзадач: {len(tasks)}",
        f"Общее время: {format_duration(total_minutes)}",
        "",
        "📋 Подзадачи:",
    ]

    for number, task in enumerate(tasks, start=1):
        priority = PRIORITY_LABELS.get(
            task["priority"],
            task["priority"]
        )

        duration = format_duration(
            task["estimated_minutes"]
        )

        lines.extend([
            "",
            f"{number}. {task['title']}",
            task["description"],
            f"⏱ Время: {duration}",
            f"Приоритет: {priority}",
        ])

    lines.extend([
        "",
        "Теперь можно получить расписание выполнения.",
    ])

    return "\n".join(lines)


async def show_analysis(
    message: Message,
    state: FSMContext
) -> None:
    """Запрашивает анализ и показывает его результат."""

    data = await state.get_data()

    if not data.get("confirmed"):
        await message.answer(
            "Сначала подтверди данные проекта."
        )
        return

    project_id = data.get("project_id")
    if not project_id:
        await message.answer("Открой сохранённый проект через меню.")
        return

    try:
        result = await analyze_project(state.key.user_id, project_id)
    except AnalysisBusy as error:
        await message.answer(str(error))
        return
    except AnalysisError as error:
        if (await state.get_data()).get("project_id") == project_id:
            await send_prompt(message, state, str(error), get_back_menu())
        return

    # Пользователь мог выйти в меню, пока Groq готовил задачи.
    if (await state.get_data()).get("project_id") != project_id:
        return
    text = format_analysis(result)

    await state.update_data(
        analysis_result=result
    )

    while len(text) > 3500:
        split_at = text.rfind("\n", 0, 3500)

        if split_at <= 0:
            split_at = 3500

        await message.answer(
            text[:split_at]
        )

        text = text[split_at:].lstrip("\n")

    await send_prompt(
        message,
        state,
        text,
        get_analysis_menu()
    )
    # При сбое доставки /retry повторно прочитает результат из SQLite.
    if (await state.get_data()).get("project_id") == project_id:
        await state.set_state(ProjectCreation.analysis_ready)


@router.message(
    ProjectCreation.waiting_for_analysis,
    Command("retry")
)
async def retry_analysis_handler(
    message: Message,
    state: FSMContext
) -> None:
    """Повторяет попытку анализа."""

    await show_analysis(message, state)


@router.message(
    ProjectCreation.waiting_for_analysis
)
async def waiting_analysis_handler(
    message: Message
) -> None:
    """Обрабатывает сообщения во время ожидания анализа."""

    await message.answer(
        "Анализ ещё не завершён.\n"
        "Если произошла ошибка, используй /retry."
    )


@router.message(
    ProjectCreation.analysis_ready
)
async def analysis_ready_handler(
    message: Message
) -> None:
    """Обрабатывает сообщения после анализа."""

    await message.answer(
        "Анализ готов.\n\n"
        "Нажми кнопку «Получить расписание» "
        "под результатом анализа."
    )