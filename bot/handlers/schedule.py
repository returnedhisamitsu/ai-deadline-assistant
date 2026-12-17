"""Получение, отображение и подтверждение расписания."""

import logging
from datetime import date

from aiogram import Router, F
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from bot.keyboards import (
    get_back_menu,
    get_schedule_menu,
    get_schedule_limit_menu,
)
from bot.mock_schedule import (
    prepare_demo_project,
    create_schedule,
    confirm_schedule,
)
from bot.states import ProjectCreation

from .analysis import format_duration
from .utils import (
    send_prompt,
    get_active_callback_message,
)


router = Router(name="schedule")
logger = logging.getLogger(__name__)


DEFAULT_DAILY_LIMIT = 90


def format_date(value: str) -> str:
    """Преобразует дату в удобный формат."""

    return date.fromisoformat(value).strftime(
        "%d.%m.%Y"
    )


def format_schedule(
    project: dict,
    schedule: dict,
    daily_limit: int
) -> str:
    """Формирует текст расписания."""

    lines = [
        "📅 Предлагаемое расписание",
        "",
        "⚠️ Демонстрационные данные.",
        "",
        f"Проект: {project['title']}",
        f"Версия: {schedule['version']}",
        f"Начало: {format_date(project['start_date'])}",
        f"Дедлайн: {format_date(project['deadline'])}",
        f"Дневной лимит: {format_duration(daily_limit)}",
        "",
    ]

    if schedule["validation_status"] == "over_capacity":
        lines.extend([
            "⚠️ Недостаточно доступного времени.",
            "",
            "Подзадачи не помещаются до дедлайна "
            "при выбранном дневном лимите.",
            "",
            "Измени доступное время, чтобы получить "
            "другой вариант расписания.",
        ])

        return "\n".join(lines)

    tasks_by_id = {
        task["id"]: task
        for task in project["tasks"]
    }

    total_minutes = 0

    for day in schedule["days"]:
        day_minutes = 0

        lines.append(
            f"📆 {format_date(day['date'])}"
        )

        for item in day["items"]:
            task = tasks_by_id[item["task_id"]]

            minutes = item["planned_minutes"]

            day_minutes += minutes

            lines.append(
                f"• {task['title']} — "
                f"{format_duration(minutes)}"
            )

        lines.append(
            f"Всего за день: {format_duration(day_minutes)}"
        )

        lines.append("")

        total_minutes += day_minutes

    lines.extend([
        f"Количество запланированных дней: "
        f"{len(schedule['days'])}",
        f"Общее время: {format_duration(total_minutes)}",
        "",
        "Подходит ли тебе это расписание?",
    ])

    return "\n".join(lines)


async def show_current_schedule(
    message: Message,
    state: FSMContext
) -> None:
    """Показывает сохранённый в FSM вариант расписания."""

    data = await state.get_data()

    project = data["demo_project"]
    schedule = data["schedule"]
    daily_limit = data["daily_limit"]

    text = format_schedule(
        project,
        schedule,
        daily_limit
    )

    can_accept = (
        schedule["validation_status"] == "valid"
        and schedule["status"] == "pending_confirmation"
    )

    await state.set_state(
        ProjectCreation.waiting_for_schedule_confirmation
    )

    await send_prompt(
        message,
        state,
        text,
        get_schedule_menu(can_accept)
    )


async def generate_schedule(
    message: Message,
    state: FSMContext,
    daily_limit: int
) -> None:
    """Получает новый вариант расписания от сервиса."""

    data = await state.get_data()

    try:
        project = data.get("demo_project")

        if project is None:
            project = await prepare_demo_project(
                data["project_draft"],
                data["analysis_result"]
            )

        previous_schedule = data.get("schedule")

        if previous_schedule is None:
            version = 1
        else:
            version = previous_schedule["version"] + 1

        schedule = await create_schedule(
            project,
            daily_limit,
            version
        )

        if schedule["validation_status"] not in (
            "valid",
            "over_capacity"
        ):
            raise ValueError(
                "Неизвестный статус проверки расписания"
            )

    except Exception:
        logger.exception(
            "Не удалось получить расписание"
        )

        await message.answer(
            "Не удалось получить расписание.\n\n"
            "Попробуй ещё раз с помощью предыдущих кнопок."
        )

        return

    await state.update_data(
        demo_project=project,
        schedule=schedule,
        daily_limit=daily_limit
    )

    await show_current_schedule(
        message,
        state
    )


@router.callback_query(
    F.data == "schedule:create"
)
async def create_schedule_handler(
    callback: CallbackQuery,
    state: FSMContext
) -> None:
    """Запрашивает первое расписание проекта."""

    message = await get_active_callback_message(
        callback,
        state,
        ProjectCreation.analysis_ready
    )

    if message is None:
        return

    await callback.answer()

    await generate_schedule(
        message,
        state,
        DEFAULT_DAILY_LIMIT
    )


@router.callback_query(
    F.data == "schedule:change"
)
async def change_schedule_handler(
    callback: CallbackQuery,
    state: FSMContext
) -> None:
    """Открывает выбор нового дневного лимита."""

    message = await get_active_callback_message(
        callback,
        state,
        ProjectCreation.waiting_for_schedule_confirmation
    )

    if message is None:
        return

    await callback.answer()

    data = await state.get_data()
    daily_limit = data["daily_limit"]

    await state.set_state(
        ProjectCreation.choosing_schedule_limit
    )

    await send_prompt(
        message,
        state,
        "🔄 Изменение расписания\n\n"
        f"Текущий дневной лимит: "
        f"{format_duration(daily_limit)}\n\n"
        "Выбери новый дневной лимит.\n\n"
        "Пока доступны два тестовых варианта.",
        get_schedule_limit_menu()
    )


@router.callback_query(
    F.data.in_({
        "schedule:limit:30",
        "schedule:limit:90",
    })
)
async def schedule_limit_handler(
    callback: CallbackQuery,
    state: FSMContext
) -> None:
    """Получает выбранный дневной лимит."""

    message = await get_active_callback_message(
        callback,
        state,
        ProjectCreation.choosing_schedule_limit
    )

    if message is None:
        return

    daily_limit = int(
        callback.data.split(":")[-1]
    )

    await callback.answer()

    await generate_schedule(
        message,
        state,
        daily_limit
    )


@router.callback_query(
    F.data == "schedule:back"
)
async def back_to_schedule_handler(
    callback: CallbackQuery,
    state: FSMContext
) -> None:
    """Возвращает к расписанию без изменений."""

    message = await get_active_callback_message(
        callback,
        state,
        ProjectCreation.choosing_schedule_limit
    )

    if message is None:
        return

    await callback.answer()

    await show_current_schedule(
        message,
        state
    )


@router.callback_query(
    F.data == "schedule:confirm"
)
async def confirm_schedule_handler(
    callback: CallbackQuery,
    state: FSMContext
) -> None:
    """Подтверждает предложенное расписание."""

    message = await get_active_callback_message(
        callback,
        state,
        ProjectCreation.waiting_for_schedule_confirmation
    )

    if message is None:
        return

    data = await state.get_data()

    schedule = data["schedule"]
    project = data["demo_project"]

    if schedule["validation_status"] != "valid":
        await callback.answer(
            "Это расписание нельзя принять.",
            show_alert=True
        )
        return

    if schedule["status"] != "pending_confirmation":
        await callback.answer(
            "Расписание уже обработано."
        )
        return

    await callback.answer()

    try:
        accepted_schedule = await confirm_schedule(
            schedule
        )

    except Exception:
        logger.exception(
            "Не удалось подтвердить расписание"
        )

        await message.answer(
            "Не удалось принять расписание. "
            "Попробуй ещё раз."
        )
        return

    await state.update_data(
        schedule=accepted_schedule
    )

    await state.set_state(
        ProjectCreation.schedule_accepted
    )

    await send_prompt(
        message,
        state,
        "✅ Расписание принято!\n\n"
        f"Проект: {project['title']}\n"
        f"Версия: {accepted_schedule['version']}\n"
        "Статус: Активное\n\n"
        "Следующий этап — управление проектом "
        "и выполнение подзадач.\n\n"
        "⚠️ Пока данные хранятся только в памяти.",
        get_back_menu()
    )


@router.message(
    StateFilter(
        ProjectCreation.waiting_for_schedule_confirmation,
        ProjectCreation.choosing_schedule_limit
    )
)
async def waiting_schedule_handler(
    message: Message
) -> None:
    """Обрабатывает сообщения во время выбора расписания."""

    await message.answer(
        "Пожалуйста, выбери действие "
        "с помощью кнопок последнего сообщения."
    )


@router.message(
    ProjectCreation.schedule_accepted
)
async def schedule_accepted_handler(
    message: Message
) -> None:
    """Обрабатывает сообщения после принятия расписания."""

    await message.answer(
        "Расписание уже принято.\n\n"
        "Управление задачами будет добавлено "
        "на следующем этапе.\n\n"
        "Используй /menu для возврата в меню."
    )