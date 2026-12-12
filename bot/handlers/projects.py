"""Просмотр проектов пользователя, задач и расписания."""

from datetime import date

from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder

from bot.mock_projects import get_projects, get_project_details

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


def format_project_details(
    project: dict,
    tasks: list[dict],
    schedule: dict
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
        lines.append("")
        lines.append(format_date(day["date"]))

        for item in day["items"]:
            task = tasks_by_id[item["task_id"]]

            lines.append(
                f"• {task['title']} — "
                f"{format_duration(item['planned_minutes'])}"
            )

    return "\n".join(lines)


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
        keyboard.button(
            text=f"📁 {project['title']}",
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
    """Отображает выбранный проект."""

    message = await get_active_callback_message(callback, state)

    if message is None:
        return

    project_id = callback.data.removeprefix("project:open:")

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

    await callback.answer()

    project, tasks, schedule = result

    keyboard = InlineKeyboardBuilder()

    keyboard.button(
        text="⬅️ К списку проектов",
        callback_data="project:list"
    )

    keyboard.button(
        text="🏠 Главное меню",
        callback_data="menu:main"
    )

    keyboard.adjust(1)

    await message.edit_text(
        format_project_details(project, tasks, schedule),
        reply_markup=keyboard.as_markup()
    )