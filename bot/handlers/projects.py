"""Просмотр проектов, выполнение задач и перепланирование."""

from datetime import date

from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from bot.mock_projects import (
    get_projects,
    get_project_details,
    complete_task,
    propose_replan,
    confirm_replan,
    discard_replan,
)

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

REPLAN_OPTIONS = {
    "time": (
        "⏱ Выбери доступное время в день:",
        [
            ("30 минут", "30"),
            ("1 час", "60"),
            ("1 час 30 минут", "90"),
            ("2 часа", "120"),
        ],
    ),
    "days": (
        "📆 Выбери доступные дни:",
        [
            ("Каждый день", "all"),
            ("По будням", "weekdays"),
            ("По выходным", "weekend"),
        ],
    ),
    "deadline": (
        "📅 Как изменить дедлайн?",
        [
            ("Продлить на 1 день", "1"),
            ("Продлить на 3 дня", "3"),
            ("Сократить на 1 день", "-1"),
        ],
    ),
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


def format_schedule(
    schedule: dict,
    tasks: list[dict]
) -> str:
    """Форматирует полученное расписание."""

    lines = [
        "📅 Расписание:",
        f"Версия: {schedule['version']}",
    ]

    if schedule["validation_status"] == "over_capacity":
        lines.extend([
            "",
            "⚠️ Недостаточно доступного времени.",
            "Измени параметры планирования.",
        ])

        return "\n".join(lines)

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

    return "\n".join(lines)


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
        format_constraints(project),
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
        text,
        reply_markup=keyboard.as_markup()
    )


async def show_project_details(
    callback: CallbackQuery,
    message: Message,
    project_id: str,
    notification: str | None = None
) -> None:
    """Получает и отображает актуальные данные проекта."""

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

    buttons = [
        (
            f"✅ {task['title']}",
            f"task:complete:{task['id']}"
        )
        for task in tasks
        if task["status"] == "pending"
    ]

    if project["status"] == "active":
        buttons.append(
            ("🔄 Перепланировать", f"rp:menu:{project_id}")
        )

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

    projects = await get_projects(callback.from_user.id)

    buttons = []

    for project in projects:
        icon = (
            "✅" if project["status"] == "completed" else "📁"
        )

        buttons.append((
            f"{icon} {project['title']}",
            f"project:open:{project['id']}"
        ))

    buttons.append(("🏠 Главное меню", "menu:main"))

    text = "📁 Мои проекты\n\n"

    if projects:
        text += "⚠️ Демонстрационные данные.\n\nВыбери проект:"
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

    await discard_replan(callback.from_user.id, project_id)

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


@router.callback_query(F.data.startswith("rp:"))
async def replan_handler(
    callback: CallbackQuery,
    state: FSMContext
) -> None:
    """Обрабатывает действия перепланирования."""

    message = await get_active_callback_message(callback, state)

    if message is None:
        return

    parts = callback.data.split(":")

    if len(parts) < 3:
        await callback.answer("Некорректное действие.")
        return

    action = parts[1]
    project_id = parts[2]
    user_id = callback.from_user.id

    result = await get_project_details(user_id, project_id)

    if result is None or result[0]["status"] != "active":
        await callback.answer(
            "Перепланирование недоступно.",
            show_alert=True
        )
        return

    project = result[0]

    back_button = (
        "⬅️ Назад",
        f"rp:menu:{project_id}"
    )

    cancel_button = (
        "Отмена",
        f"project:open:{project_id}"
    )

    if action == "menu":

        await discard_replan(user_id, project_id)

        await edit_screen(
            callback,
            message,
            "🔄 Перепланирование\n\n"
            f"{format_constraints(project)}\n\n"
            "Что необходимо изменить?",
            [
                (
                    "⏱ Доступное время",
                    f"rp:field:{project_id}:time"
                ),
                (
                    "📆 Доступные дни",
                    f"rp:field:{project_id}:days"
                ),
                (
                    "📅 Дедлайн",
                    f"rp:field:{project_id}:deadline"
                ),
                (
                    "⏭ Пропустил сегодняшний день",
                    f"rp:set:{project_id}:skip:today"
                ),
                cancel_button,
            ]
        )

    elif action == "field" and len(parts) == 4:

        field = parts[3]
        option = REPLAN_OPTIONS.get(field)

        if option is None:
            await callback.answer("Неизвестный параметр.")
            return

        text, values = option

        buttons = [
            (
                title,
                f"rp:set:{project_id}:{field}:{value}"
            )
            for title, value in values
        ]

        buttons.append(back_button)

        await edit_screen(
            callback,
            message,
            text,
            buttons
        )

    elif action == "set" and len(parts) == 5:

        field, value = parts[3], parts[4]

        proposal = await propose_replan(
            user_id,
            project_id,
            field,
            value
        )

        if proposal is None:
            await callback.answer(
                "Не удалось сформировать расписание.",
                show_alert=True
            )
            return

        project, tasks, schedule, progress = proposal

        text = (
            "📅 Новое расписание\n\n"
            f"{format_constraints(project)}\n\n"
            f"{format_progress(progress)}\n\n"
            f"{format_schedule(schedule, tasks)}\n\n"
            "Выполненные задачи сохранены.\n"
            "Текущий план пока не изменён."
        )

        buttons = []

        if schedule["validation_status"] == "valid":
            buttons.append((
                "✅ Принять расписание",
                f"rp:accept:{project_id}:{schedule['version']}"
            ))

        buttons.extend([
            (
                "⬅️ Изменить параметры",
                f"rp:menu:{project_id}"
            ),
            cancel_button,
        ])

        await edit_screen(
            callback,
            message,
            text,
            buttons
        )

    elif (
        action == "accept"
        and len(parts) == 4
        and parts[3].isdigit()
    ):

        accepted = await confirm_replan(
            user_id,
            project_id,
            int(parts[3])
        )

        if not accepted:
            await callback.answer(
                "Расписание устарело или недоступно.",
                show_alert=True
            )
            return

        await show_project_details(
            callback,
            message,
            project_id,
            notification="Новое расписание принято!"
        )

    else:
        await callback.answer("Неизвестное действие.")