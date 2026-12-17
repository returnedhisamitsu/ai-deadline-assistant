"""Просмотр проектов, выполнение задач и перепланирование."""

import asyncio
import logging
from secrets import token_hex
from datetime import date

from aiogram import Router, F
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from services.project_service import remove_project
from services.schedule_service import ProgressError, replan_project, update_progress_and_reschedule
from services.project_view_service import get_user_project_views, get_project_view

from bot.states import ProjectCreation
from .analysis import format_duration, show_analysis
from .utils import get_active_callback_message


router = Router(name="projects")


class ProjectDeletion(StatesGroup):
    confirming = State()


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
        format_schedule(schedule, tasks) if project["status"] != "completed" else ""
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

    if callback.data.startswith("rp:") and message.text == text:
        notification = "Расписание уже актуально. Переносить задачи не нужно."
    await callback.answer(notification)

    markup = keyboard.as_markup()
    if len(text) > 3900:
        text = text[:3900] + "\n… (часть данных не показана)"
    if message.text == text and message.reply_markup == markup:
        return
    try:
        await message.edit_text(text, parse_mode=None, reply_markup=markup)
    except TelegramBadRequest as error:
        # Telegram может уже показывать результат параллельного обновления.
        if "message is not modified" not in error.message.lower():
            raise


async def show_project_details(
    callback: CallbackQuery,
    message: Message,
    project_id: str,
    notification: str | None = None,
    page: int = 0,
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
    done = {task["id"] for task in tasks if task["status"] == "completed"}
    available = [task for task in tasks if task["id"] not in done
                 and done.issuperset(task["depends_on"])]
    page_size = 8
    page = min(max(page, 0), max(0, (len(available) - 1) // page_size))
    offset = page * page_size
    for task in available[offset:offset + page_size]:
        buttons.append((f"✅ Выполнить: {task['title'][:45]}",
                        f"task:complete:{project['id']}:{task['id']}"))
    if page:
        buttons.append(("← Предыдущие задачи", f"tasks:page:{project['id']}:{page - 1}"))
    if offset + page_size < len(available):
        buttons.append(("Следующие задачи →", f"tasks:page:{project['id']}:{page + 1}"))
    if not tasks and project["status"] != "completed":
        buttons.append(("✨ Сгенерировать план", f"project:analyze:{project['id']}"))
    if len(done) < len(tasks):
        label = "Перепланировать" if schedule else "Составить расписание"
        buttons.append((f"📅 {label}", f"rp:{project['id']}"))
    elif tasks and notification:
        notification = "Все задачи выполнены! Проект завершён."

    buttons.extend([
        ("🗑 Удалить проект", f"project:delete:{project['id']}"),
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

    await show_project_list(callback, message)


async def show_project_list(
    callback: CallbackQuery, message: Message, notification: str | None = None
) -> None:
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
        buttons,
        notification
    )


@router.callback_query(F.data.startswith("project:delete:"))
async def ask_delete_project(callback: CallbackQuery, state: FSMContext) -> None:
    message = await get_active_callback_message(callback, state)
    if message is None:
        return
    if await state.get_state() is not None:
        await callback.answer("Открой проект заново через /menu.")
        return
    try:
        project_id = int(callback.data.removeprefix("project:delete:"))
        view = await asyncio.to_thread(get_project_view, callback.from_user.id, project_id)
    except (ValueError, OverflowError):
        view = None
    except Exception:
        logger.exception("Ошибка проверки проекта перед удалением")
        await callback.answer("Не удалось открыть проект.", show_alert=True)
        return
    if view is None:
        await callback.answer("Проект недоступен.", show_alert=True)
        return

    token = token_hex(12)
    await state.set_data({"delete_token": token, "delete_project_id": project_id,
                          "active_message_id": message.message_id})
    await state.set_state(ProjectDeletion.confirming)
    await edit_screen(
        callback, message,
        f"Удалить проект «{view['project']['title']}»?\n\n"
        "Вместе с проектом удалятся задачи, расписания, анализ и история диалога. "
        "Восстановить их будет нельзя.",
        [("⬅️ Отмена", f"delete:cancel:{token}"),
         ("🗑 Да, удалить проект", f"delete:confirm:{token}")],
    )


@router.callback_query(F.data.startswith("delete:"))
async def resolve_delete_project(callback: CallbackQuery, state: FSMContext) -> None:
    message = await get_active_callback_message(callback, state, ProjectDeletion.confirming)
    if message is None:
        return
    data = await state.get_data()
    token = data.get("delete_token")
    if not token or callback.data not in (f"delete:cancel:{token}", f"delete:confirm:{token}"):
        await callback.answer("Это подтверждение устарело.")
        return

    project_id = data["delete_project_id"]
    if callback.data == f"delete:cancel:{token}":
        await state.clear()
        await show_project_details(callback, message, str(project_id))
        return

    # Одноразовое подтверждение погашаем до передачи управления в поток SQLite.
    await state.clear()
    try:
        await asyncio.to_thread(remove_project, project_id, callback.from_user.id)
    except ValueError:
        await show_project_list(callback, message, "Проект уже удалён или недоступен.")
        return
    except Exception:
        logger.exception("Ошибка удаления проекта")
        await show_project_list(callback, message, "Не удалось удалить проект. Попробуй снова.")
        return
    await show_project_list(callback, message, "Проект удалён.")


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


@router.callback_query(F.data.startswith("project:analyze:"))
async def resume_analysis(callback: CallbackQuery, state: FSMContext) -> None:
    """Восстанавливает запуск анализа из сохранённого проекта после выхода или перезапуска."""
    if await state.get_state() is not None:
        await callback.answer("Сначала заверши текущее действие или открой /menu.")
        return
    message = await get_active_callback_message(callback, state)
    if message is None:
        return
    try:
        project_id = int(callback.data.removeprefix("project:analyze:"))
        view = await asyncio.to_thread(get_project_view, callback.from_user.id, project_id)
    except (ValueError, OverflowError):
        view = None
    except Exception:
        logger.exception("Ошибка загрузки проекта для анализа")
        await callback.answer("Не удалось загрузить проект.", show_alert=True)
        return
    if not view or view["tasks"] or view["project"]["status"] == "completed":
        await callback.answer("Проект недоступен или план уже создан.", show_alert=True)
        return

    await callback.answer("Готовлю план…")
    await state.set_data({"project_id": project_id, "confirmed": True,
                          "active_message_id": message.message_id})
    await state.set_state(ProjectCreation.waiting_for_analysis)
    await show_analysis(message, state)


@router.callback_query(F.data.startswith("task:complete:") | F.data.startswith("rp:")
                       | F.data.startswith("tasks:page:"))
async def project_action(callback: CallbackQuery, state: FSMContext) -> None:
    """Обновляет проект владельца и заново загружает его карточку."""
    message = await get_active_callback_message(callback, state)
    if message is None:
        return

    parts = callback.data.split(":")
    user_id = callback.from_user.id
    try:
        if len(parts) == 4 and parts[:2] == ["tasks", "page"]:
            await show_project_details(callback, message, parts[2], page=int(parts[3]))
            return
        if len(parts) == 4 and parts[:2] == ["task", "complete"]:
            project_id, task_id = map(int, parts[2:])
            plan = await asyncio.to_thread(
                update_progress_and_reschedule, project_id, task_id, 0, user_id
            )
            notice = ("Задача выполнена. Оставшиеся задачи уже перепланированы." if plan else
                      "Задача выполнена. До дедлайна не хватает времени на оставшиеся задачи.")
        elif len(parts) == 2 and parts[0] == "rp":
            project_id = int(parts[1])
            await asyncio.to_thread(replan_project, user_id, project_id)
            notice = "Расписание пересчитано."
        else:
            raise ProgressError("Открой актуальную карточку проекта.")
    except ProgressError as error:
        await callback.answer(str(error), show_alert=True)
        return
    except (ValueError, OverflowError):
        await callback.answer("Не удалось обновить проект. Проверь задачи и сроки.", show_alert=True)
        return
    except Exception:
        logger.exception("Ошибка обновления проекта")
        await callback.answer("Изменения не сохранены. Повтори попытку.", show_alert=True)
        return

    await show_project_details(callback, message, str(project_id), notice)
