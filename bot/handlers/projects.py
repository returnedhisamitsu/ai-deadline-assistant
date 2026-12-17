"""Просмотр проектов, выполнение задач и перепланирование."""

import asyncio
import logging
from datetime import date

from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from services.project_view_service import get_user_project_views, get_project_view

from .analysis import format_duration
from .utils import get_active_callback_message


router = Router(name="projects")


PROJECT_STATUS_LABELS = {
    "draft": "Черновик",
    "active": "Активный",
    "completed": "Завершён",
}

WEEKDAY_NAMES = [
    "Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"
]

logger = logging.getLogger(__name__)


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


def format_constraints(project: dict) -> str:
    """Отображает параметры планирования."""

    weekdays = ", ".join(
        WEEKDAY_NAMES[day - 1]
        for day in project["available_weekdays"]
    )

    return (
        f"Дедлайн: {format_date(project['deadline'])}\n"
        "Доступное время в день: "
        f"{format_duration(project['daily_available_minutes'])}\n"
        f"Доступные дни: {weekdays}"
    )


def format_schedule(schedule: dict | None, tasks: list[dict]) -> str:
    if schedule is None:
        return "📅 Активное расписание пока не создано."
    lines = ["📅 Расписание:"]
    if not schedule["days"]:
        return "📅 Расписание не содержит запланированных задач."

    tasks_by_id = {
        task["id"]: task
        for task in tasks
    }

    for day in schedule["days"]:
        lines.extend(["", format_date(day["date"])])

        for item in day["items"]:
            task = tasks_by_id.get(item["task_id"], {"title": "Задача недоступна", "status": "pending"})

            icon = (
                "✅" if task["status"] == "completed" else "•"
            )

            lines.append(
                f"{icon} {task['title']} — "
                f"{format_duration(item['planned_minutes'])}"
            )

    return "\n".join(lines)


def format_project_details(
    project: dict,
    tasks: list[dict],
    schedule: dict | None,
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
        project["description"],
        "",
        f"Статус: {status}",
        format_constraints(project),
        "",
        format_progress(progress),
        "",
        "📋 Задачи:",
    ]

    if not tasks:
        lines.append("Задачи пока не созданы.")

    for task in tasks:
        icon = "✅" if task["status"] == "completed" else "○"

        lines.append(
            f"{icon} {task['title']} — "
            f"{format_duration(task['estimated_minutes'])}"
        )

    lines.extend([
        "",
        format_schedule(schedule, tasks)
    ])

    if project["status"] == "completed":
        lines.extend(["", "🎉 Все задачи выполнены!"])

    return "\n".join(lines)


async def edit_screen(
    callback: CallbackQuery,
    message: Message,
    text: str,
    buttons: list[tuple[str, str]],
    notification: str | None = None
) -> None:
    """Обновляет сообщение и его клавиатуру."""

    keyboard = InlineKeyboardBuilder()

    for title, callback_data in buttons:
        keyboard.button(
            text=title,
            callback_data=callback_data
        )

    keyboard.adjust(1)

    await callback.answer(notification)

    await message.edit_text(
        text if len(text) <= 3900 else text[:3900] + "\n… (часть данных не показана)",
        parse_mode=None,
        reply_markup=keyboard.as_markup()
    )


async def show_project_details(
    callback: CallbackQuery,
    message: Message,
    project_id: str,
    notification: str | None = None
) -> None:
    """Получает и отображает актуальные данные проекта."""

    try:
        result = await asyncio.to_thread(get_project_view, callback.from_user.id, int(project_id))
    except (ValueError, OverflowError):
        result = None
    except Exception:
        logger.exception("Ошибка загрузки проекта")
        await callback.answer("Не удалось загрузить проект.", show_alert=True)
        return
    if result is None:
        await callback.answer("Проект не найден.", show_alert=True)
        return

    project = result["project"]
    tasks = result["tasks"]
    schedule = result["schedule"]
    progress = result["progress"]
    buttons = []

    buttons.extend([
        ("⬅️ К списку проектов", "project:list"),
        ("🏠 Главное меню", "menu:main"),
    ])

    await edit_screen(
        callback,
        message,
        format_project_details(
            project, tasks, schedule, progress
        ),
        buttons,
        notification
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

    await state.clear()

    try:
        views = await asyncio.to_thread(get_user_project_views, callback.from_user.id)
    except Exception:
        logger.exception("Ошибка загрузки списка проектов")
        await callback.answer("Не удалось загрузить проекты.", show_alert=True)
        return
    projects = [view["project"] for view in views]

    buttons = []

    for project in projects:
        icon = (
            "✅" if project["status"] == "completed" else "📁"
        )

        buttons.append((
            f"{icon} {project['title'][:60]}",
            f"project:open:{project['id']}"
        ))

    buttons.append(("🏠 Главное меню", "menu:main"))

    text = "📁 Мои проекты\n\n"

    if projects:
        text += "Выбери проект:"
    else:
        text += "У тебя пока нет проектов."

    await edit_screen(
        callback,
        message,
        text,
        buttons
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


@router.callback_query(F.data.startswith("task:complete:") | F.data.startswith("rp:"))
async def unavailable_action(callback: CallbackQuery) -> None:
    """Старые кнопки не должны обращаться к демонстрационным данным."""
    await callback.answer("Действие пока недоступно.", show_alert=True)
