"""Просмотр проектов, выполнение задач и отображение прогресса."""

from datetime import date

from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from bot.mock_projects import (
    get_projects,
    get_project_details,
    complete_task,
)

from .analysis import format_duration
from .utils import get_active_callback_message


router = Router(name="projects")


PROJECT_STATUS_LABELS = {
    "draft": "Черновик",
    "active": "Активный",
    "completed": "Завершён",
}


def format_date(value: str) -> str:
    """Форматирует дату для пользователя."""

    return date.fromisoformat(value).strftime("%d.%m.%Y")


def format_progress(progress: dict) -> str:
    """Форматирует полученные данные о прогрессе."""

    percent = progress["progress_percent"]

    filled = int(percent / 10)
    progress_bar = "■" * filled + "□" * (10 - filled)

    return (
        "📊 Прогресс проекта:\n"
        f"{progress_bar} {percent:g}%\n"
        f"Выполнено задач: {progress['completed_tasks']}"
        f" из {progress['total_tasks']}\n"
        "Вес выполненных задач: "
        f"{progress['completed_weight_minutes']}"
        f" из {progress['total_weight_minutes']} мин"
    )


def format_project_details(
    project: dict,
    tasks: list[dict],
    schedule: dict,
    progress: dict
) -> str:
    """Формирует текст с информацией о проекте."""

    status = PROJECT_STATUS_LABELS.get(
        project["status"],
        project["status"]
    )

    lines = [
        f"📁 {project['title']}",
        "",
        "⚠️ Демонстрационные данные.",
        "",
        f"Статус: {status}",
        f"Дедлайн: {format_date(project['deadline'])}",
        (
            "Доступное время в день: "
            f"{format_duration(project['daily_available_minutes'])}"
        ),
        "",
        format_progress(progress),
        "",
        "📋 Задачи:",
    ]

    for task in tasks:
        icon = "✅" if task["status"] == "completed" else "○"

        lines.append(
            f"{icon} {task['title']} — "
            f"{format_duration(task['estimated_minutes'])}"
        )

    lines.extend(["", "📅 Расписание:"])

    tasks_by_id = {
        task["id"]: task
        for task in tasks
    }

    for day in schedule["days"]:
        lines.extend(["", format_date(day["date"])])

        for item in day["items"]:
            task = tasks_by_id[item["task_id"]]

            icon = (
                "✅" if task["status"] == "completed" else "•"
            )

            lines.append(
                f"{icon} {task['title']} — "
                f"{format_duration(item['planned_minutes'])}"
            )

    if project["status"] == "completed":
        lines.extend(["", "🎉 Все задачи выполнены!"])

    return "\n".join(lines)


async def show_project_details(
    callback: CallbackQuery,
    message: Message,
    project_id: str,
    notification: str | None = None
) -> None:
    """Получает и отображает актуальную информацию о проекте."""

    result = await get_project_details(
        callback.from_user.id,
        project_id
    )

    if result is None:
        await callback.answer(
            "Проект не найден.",
            show_alert=True
        )
        return

    project, tasks, schedule, progress = result

    keyboard = InlineKeyboardBuilder()

    for task in tasks:
        if task["status"] == "pending":
            keyboard.button(
                text=f"✅ {task['title']}",
                callback_data=f"task:complete:{task['id']}"
            )

    keyboard.button(
        text="⬅️ К списку проектов",
        callback_data="project:list"
    )

    keyboard.button(
        text="🏠 Главное меню",
        callback_data="menu:main"
    )

    keyboard.adjust(1)

    await callback.answer(notification)

    await message.edit_text(
        format_project_details(
            project, tasks, schedule, progress
        ),
        reply_markup=keyboard.as_markup()
    )


@router.callback_query(F.data == "project:list")
async def projects_handler(
    callback: CallbackQuery,
    state: FSMContext
) -> None:
    """Отображает список проектов."""

    message = await get_active_callback_message(callback, state)

    if message is None:
        return

    await callback.answer()
    await state.clear()

    projects = await get_projects(callback.from_user.id)

    keyboard = InlineKeyboardBuilder()

    for project in projects:
        icon = (
            "✅" if project["status"] == "completed" else "📁"
        )

        keyboard.button(
            text=f"{icon} {project['title']}",
            callback_data=f"project:open:{project['id']}"
        )

    keyboard.button(
        text="🏠 Главное меню",
        callback_data="menu:main"
    )

    keyboard.adjust(1)

    text = "📁 Мои проекты\n\n"

    if projects:
        text += "⚠️ Демонстрационные данные.\n\nВыбери проект:"
    else:
        text += "У тебя пока нет проектов."

    await message.edit_text(
        text,
        reply_markup=keyboard.as_markup()
    )


@router.callback_query(F.data.startswith("project:open:"))
async def open_project_handler(
    callback: CallbackQuery,
    state: FSMContext
) -> None:
    """Открывает выбранный проект."""

    message = await get_active_callback_message(callback, state)

    if message is None:
        return

    project_id = callback.data.removeprefix("project:open:")

    await show_project_details(
        callback,
        message,
        project_id
    )


@router.callback_query(F.data.startswith("task:complete:"))
async def complete_task_handler(
    callback: CallbackQuery,
    state: FSMContext
) -> None:
    """Отмечает задачу выполненной и обновляет проект."""

    message = await get_active_callback_message(callback, state)

    if message is None:
        return

    task_id = callback.data.removeprefix("task:complete:")

    project_id = await complete_task(
        callback.from_user.id,
        task_id
    )

    if project_id is None:
        await callback.answer(
            "Задача уже выполнена или не найдена.",
            show_alert=True
        )
        return

    await show_project_details(
        callback,
        message,
        project_id,
        notification="Задача выполнена!"
    )