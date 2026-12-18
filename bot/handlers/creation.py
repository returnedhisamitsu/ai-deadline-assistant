"""Создание проекта, уточняющий диалог и подтверждение данных."""

import json
from uuid import uuid4

from aiogram.filters import Command
from aiogram.fsm.state import State, StatesGroup
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext

from bot.keyboards import (
    EDIT_FIELDS,
    get_cancel_menu,
    get_question_menu,
    get_confirmation_menu,
    get_edit_menu,
    get_edit_input_menu,
)
from bot.states import ProjectCreation
from services import conversation_service as dialog

from .analysis import show_analysis
from .utils import (
    send_prompt,
    get_active_callback_message,
)


router = Router(name="creation")


class Survey(StatesGroup):
    pending = State()
    failed = State()


FIELD_LIMITS = {
    "deadline": 300,
    "daily_available_minutes": 4,
    "available_weekdays": 30,
    "skills": 400,
    "title": 100,
    "description": 1500,
    "experience_level": 300,
    "notes": 300,
}


def format_project_summary(
    project_draft: dict
) -> str:
    """Формирует текст сводки проекта."""

    context = project_draft.get("user_context") or {}

    experience = (
        context.get("experience_level")
        or "Не указано"
    )

    notes = context.get("notes") or "Не указано"

    skills = ", ".join(context.get("skills") or []) or "Не указаны"
    days = ", ".join("Пн Вт Ср Чт Пт Сб Вс".split()[day - 1]
                     for day in project_draft.get("available_weekdays") or []
                     if isinstance(day, int) and 1 <= day <= 7)
    minutes = project_draft.get("daily_available_minutes")

    return (
        "📋 Проверь информацию о проекте\n\n"
        f"Название: {project_draft.get('title') or 'Не указано'}\n\n"
        f"Описание: {project_draft.get('description') or 'Не указано'}\n\n"
        f"Дедлайн: {project_draft.get('deadline') or 'Не указан'}\n"
        f"Минут в день: {minutes or 'Не указано'}\n"
        f"Рабочие дни: {days or 'Не указаны'}\n"
        f"Навыки: {skills[:400]}\n"
        f"Уровень подготовки: {experience[:300]}\n"
        f"Трудности: {notes[:300]}\n\n"
        "Всё верно?"
    )


async def show_confirmation(
    message: Message,
    state: FSMContext
) -> None:
    """Отображает сводку и кнопки подтверждения."""

    data = await state.get_data()
    project_draft = data["project_draft"]

    await state.update_data(
        question_field=None,
        editing_field=None
    )

    await state.set_state(
        ProjectCreation.waiting_for_confirmation
    )

    await send_prompt(
        message,
        state,
        format_project_summary(project_draft),
        get_confirmation_menu()
    )


async def show_dialog_step(message: Message, state: FSMContext, text: str | None = None) -> None:
    """Передаёт ввод сервису и показывает ответ в текущем диалоге."""
    data = await state.get_data()
    previous = await state.get_state()
    if previous == Survey.pending.state:
        await wait_for_survey(message)
        return
    request_id = uuid4().hex
    await state.set_state(Survey.pending)
    await state.update_data(survey_request=request_id)
    try:
        result = await dialog.process_user_message(state.key.user_id, data["draft_id"], text)
    except dialog.ConversationError as error:
        if (await state.get_data()).get("survey_request") == request_id:
            if isinstance(error, (dialog.StorageError, dialog.DraftNotFound, dialog.AIConfigurationError)):
                await state.clear()
            elif isinstance(error, dialog.RetryNeeded):
                await state.set_state(Survey.failed)
            else:
                await state.set_state(previous)
            await message.answer(str(error))
        return

    if (await state.get_data()).get("survey_request") == request_id:
        await display_step(message, state, result)


async def display_step(message: Message, state: FSMContext, result: dict) -> None:
    if result["status"] == "need_info":
        await show_question(message, state, result["message"], result["field"])
    elif result["status"] == "ready_for_confirmation":
        await state.update_data(project_draft=result["collected_data"])
        await show_confirmation(message, state)
    elif result["status"] == "description":
        await ask_description(message, state)
    else:
        await state.set_state(Survey.failed)
        await message.answer("Ответ сохранён. Введи /retry, чтобы продолжить опрос.")


async def show_question(message: Message, state: FSMContext, question: str, field: str) -> None:
    await state.update_data(question_field=field)
    await state.set_state(ProjectCreation.waiting_for_answer)
    await send_prompt(message, state, f"❓ {question}", get_question_menu(field))


@router.message(Survey.failed, Command("retry"))
async def retry_survey(message: Message, state: FSMContext) -> None:
    await show_dialog_step(message, state)


@router.message(Survey.pending)
async def wait_for_survey(message: Message) -> None:
    await message.answer("Ещё жду ответ AI. Для отмены введи /cancel.")


@router.callback_query(F.data == "project:create")
async def create_project_handler(
    callback: CallbackQuery,
    state: FSMContext
) -> None:
    """Начинает создание проекта."""

    if await state.get_state() is not None:
        await callback.answer(
            "У тебя уже есть активный диалог.",
            show_alert=True
        )
        return

    if not isinstance(callback.message, Message):
        await callback.answer(
            "Сообщение недоступно."
        )
        return

    await callback.answer()
    try:
        result = await dialog.open_dialog(state.key.user_id)
    except dialog.ConversationError as error:
        await callback.message.answer(str(error))
        return

    await state.set_data({"draft_id": result["draft_id"], "confirmed": False})
    if result["status"] != "title":
        await callback.message.edit_text("Продолжаем сохранённый проект. Для удаления введи /cancel.")
        await display_step(callback.message, state, result)
        return

    await state.set_state(
        ProjectCreation.waiting_for_title
    )

    await callback.message.edit_text(
        "➕ Создание проекта\n\n"
        "Шаг 1. Введи название проекта.\n\n"
        "Например: Подготовка к экзамену по Python",
        reply_markup=get_cancel_menu()
    )

    await state.update_data(
        active_message_id=callback.message.message_id
    )


@router.message(
    ProjectCreation.waiting_for_title,
    F.text,
    ~F.text.startswith("/")
)
async def project_title_handler(
    message: Message,
    state: FSMContext
) -> None:
    """Получает название проекта."""

    title = (message.text or "").strip()

    if not title:
        await message.answer(
            "Название не может быть пустым."
        )
        return

    if len(title) > FIELD_LIMITS["title"]:
        await message.answer(
            "Название должно содержать "
            "не более 100 символов."
        )
        return

    data = await state.get_data()
    try:
        await dialog.set_title(state.key.user_id, data["draft_id"], title)
    except dialog.ConversationError as error:
        await message.answer(str(error))
        return
    await ask_description(message, state)


async def ask_description(message: Message, state: FSMContext) -> None:

    await state.set_state(
        ProjectCreation.waiting_for_description
    )

    await send_prompt(
        message,
        state,
        "✅ Название принято!\n\n"
        "Шаг 2. Опиши своё задание.\n\n"
        "Расскажи, что тебе необходимо сделать.",
        get_cancel_menu()
    )


@router.message(
    ProjectCreation.waiting_for_description,
    F.text,
    ~F.text.startswith("/")
)
async def project_description_handler(
    message: Message,
    state: FSMContext
) -> None:
    """Получает описание и запускает опрос."""

    description = (message.text or "").strip()

    if not description:
        await message.answer(
            "Описание не может быть пустым."
        )
        return

    if len(description) > FIELD_LIMITS["description"]:
        await message.answer(
            "Описание должно содержать "
            "не более 1500 символов."
        )
        return

    await show_dialog_step(message, state, description)


@router.message(
    ProjectCreation.waiting_for_answer,
    F.text,
    ~F.text.startswith("/")
)
async def question_answer_handler(
    message: Message,
    state: FSMContext
) -> None:
    """Получает текстовый ответ на вопрос."""

    answer = (message.text or "").strip()

    if not answer:
        await message.answer(
            "Ответ не может быть пустым."
        )
        return

    if len(answer) > 300:
        await message.answer(
            "Ответ должен содержать "
            "не более 300 символов."
        )
        return

    await show_dialog_step(
        message,
        state,
        answer
    )


@router.callback_query(
    F.data.startswith("project:unknown:")
)
async def unknown_answer_handler(
    callback: CallbackQuery,
    state: FSMContext
) -> None:
    """Обрабатывает ответ «Не знаю»."""

    message = await get_active_callback_message(
        callback,
        state,
        ProjectCreation.waiting_for_answer
    )

    if message is None:
        return

    data = await state.get_data()
    field = data.get("question_field")

    expected_callback = f"project:unknown:{field}"

    if callback.data != expected_callback:
        await callback.answer(
            "Этот вопрос уже неактуален."
        )
        return

    await callback.answer()

    await message.edit_reply_markup(
        reply_markup=None
    )

    await show_dialog_step(
        message,
        state,
        "Не знаю"
    )


@router.callback_query(F.data == "project:confirm")
async def confirm_project_handler(
    callback: CallbackQuery,
    state: FSMContext
) -> None:
    """Подтверждает исходные данные и запускает анализ."""

    message = await get_active_callback_message(
        callback,
        state,
        ProjectCreation.waiting_for_confirmation
    )

    if message is None:
        return

    data = await state.get_data()
    await callback.answer()
    try:
        project = await dialog.confirm_project(state.key.user_id, data["draft_id"])
    except dialog.RequiredFieldError as error:
        await state.update_data(project_draft=error.data, editing_field=error.field)
        await state.set_state(ProjectCreation.waiting_for_edit_value)
        await message.edit_reply_markup(reply_markup=None)
        await send_prompt(message, state, str(error), get_edit_input_menu())
        return
    except dialog.ConversationError as error:
        await message.answer(str(error))
        return

    # Сохраняем ID реального проекта для следующего этапа.
    project_data = project.model_dump(mode="json")
    project_data["user_context"] = json.loads(project.user_context or "{}")
    await state.update_data(
        confirmed=True, project_id=project.id,
        project_draft=project_data, draft_id=None,
    )
    await state.set_state(ProjectCreation.waiting_for_analysis)
    await message.edit_text(
        "✅ Проект сохранён!\n\n"
        "Подготавливаю результат анализа…"
    )
    await show_analysis(message, state)


@router.callback_query(F.data == "project:edit")
async def edit_project_handler(
    callback: CallbackQuery,
    state: FSMContext
) -> None:
    """Открывает меню выбора поля."""

    message = await get_active_callback_message(
        callback,
        state,
        ProjectCreation.waiting_for_confirmation
    )

    if message is None:
        return

    await callback.answer()

    await state.set_state(
        ProjectCreation.choosing_field
    )

    await message.edit_text(
        "✏️ Изменение данных проекта\n\n"
        "Какое поле хочешь изменить?",
        reply_markup=get_edit_menu()
    )


@router.callback_query(
    F.data.startswith("project:edit:")
)
async def choose_edit_field_handler(
    callback: CallbackQuery,
    state: FSMContext
) -> None:
    """Получает название редактируемого поля."""

    message = await get_active_callback_message(
        callback,
        state,
        ProjectCreation.choosing_field
    )

    if message is None:
        return

    field = (callback.data or "").split(":")[-1]

    if field not in EDIT_FIELDS:
        await callback.answer(
            "Неизвестное поле."
        )
        return

    await callback.answer()

    data = await state.get_data()
    project_draft = data["project_draft"]

    source = (project_draft.get("user_context") or {}) if field in (
        "experience_level", "notes", "skills"
    ) else project_draft
    current_value = source.get(field)
    if isinstance(current_value, list):
        current_value = ", ".join(map(str, current_value))
    if isinstance(current_value, str):
        current_value = current_value[:1500]

    current_value = current_value or "Не указано"

    await state.update_data(
        editing_field=field
    )

    await state.set_state(
        ProjectCreation.waiting_for_edit_value
    )

    extra_hint = {
        "deadline": " Можно написать «1 год», «через две недели» или «15.06.2028».",
        "daily_available_minutes": " Введи число от 1 до 1440.",
        "available_weekdays": " Введи дни через запятую, например 1, 3, 5 (Пн = 1, Вс = 7).",
        "skills": " Перечисли навыки через запятую или напиши «Не знаю».",
        "notes": " Если не знаешь ответ, напиши «Не знаю».",
        "experience_level": " Если не знаешь ответ, напиши «Не знаю».",
    }.get(field, "")

    await message.edit_text(
        f"✏️ Редактирование: {EDIT_FIELDS[field]}\n\n"
        f"Текущее значение: {current_value}\n\n"
        "Введи новое значение."
        f"{extra_hint}",
        reply_markup=get_edit_input_menu()
    )


@router.message(
    ProjectCreation.waiting_for_edit_value,
    F.text,
    ~F.text.startswith("/")
)
async def edit_value_handler(
    message: Message,
    state: FSMContext
) -> None:
    """Получает новое значение и обновляет черновик."""

    value = (message.text or "").strip()

    data = await state.get_data()
    field = data.get("editing_field")

    if field not in EDIT_FIELDS:
        await message.answer(
            "Не удалось определить поле."
        )

        await show_confirmation(
            message,
            state
        )
        return

    if not value:
        await message.answer(
            "Значение не может быть пустым."
        )
        return

    max_length = FIELD_LIMITS[field]

    if len(value) > max_length:
        await message.answer(
            f"Значение должно содержать "
            f"не более {max_length} символов."
        )
        return

    try:
        updated_draft = await dialog.edit_field(state.key.user_id, data["draft_id"], field, value)
    except dialog.ConversationError as error:
        await message.answer(str(error))
        return

    await state.update_data(project_draft=updated_draft, confirmed=False, editing_field=None)

    await message.answer(
        "✅ Данные успешно обновлены."
    )

    await show_confirmation(
        message,
        state
    )


@router.callback_query(F.data == "project:summary")
async def back_to_summary_handler(
    callback: CallbackQuery,
    state: FSMContext
) -> None:
    """Возвращает к сводке без изменения данных."""

    message = await get_active_callback_message(
        callback,
        state,
        ProjectCreation.choosing_field,
        ProjectCreation.waiting_for_edit_value
    )

    if message is None:
        return

    await callback.answer()

    await message.edit_reply_markup(
        reply_markup=None
    )

    await show_confirmation(
        message,
        state
    )


@router.message(
    ProjectCreation.waiting_for_confirmation
)
async def waiting_confirmation_handler(message: Message) -> None:
    """Обрабатывает сообщения во время подтверждения."""

    await message.answer(
        "Проверь собранные данные и выбери действие "
        "с помощью кнопок под сводкой проекта."
    )


@router.message(ProjectCreation.choosing_field)
async def waiting_field_handler(message: Message) -> None:
    """Напоминает о необходимости выбрать поле."""

    await message.answer(
        "Выбери поле для изменения "
        "с помощью кнопок."
    )