"""Обработчики Telegram-команд и сообщений."""

from aiogram import Router, F
from aiogram.filters import CommandStart, Command, StateFilter
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
)
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State

from bot.keyboards import (
    EDIT_FIELDS,
    get_main_menu,
    get_back_menu,
    get_cancel_menu,
    get_question_menu,
    get_confirmation_menu,
    get_edit_menu,
    get_edit_input_menu,
)
from bot.states import ProjectCreation
from bot.mock_service import collect_info, update_draft


router = Router()


WELCOME_TEXT = (
    "👋 Привет!\n\n"
    "Я AI Deadline Assistant — твой интеллектуальный "
    "помощник в планировании учебной деятельности.\n\n"
    "📋 Разбиение заданий на подзадачи\n"
    "📅 Индивидуальное расписание\n"
    "📊 Отслеживание прогресса\n"
    "🔄 Адаптивное планирование\n\n"
    "Выбери действие:"
)


HELP_TEXT = (
    "ℹ️ Помощь\n\n"
    "Я помогу тебе организовать учебную деятельность "
    "и выполнить задания к дедлайну.\n\n"
    "Доступные команды:\n"
    "/start — запуск бота\n"
    "/menu — главное меню\n"
    "/help — справка\n"
    "/cancel — отмена текущего действия"
)


FIELD_LIMITS = {
    "title": 100,
    "description": 1500,
    "experience_level": 300,
    "notes": 300,
}


async def send_prompt(
    message: Message,
    state: FSMContext,
    text: str,
    keyboard: InlineKeyboardMarkup
) -> None:
    """Отправляет сообщение и запоминает его ID."""

    sent_message = await message.answer(
        text,
        reply_markup=keyboard
    )

    await state.update_data(
        active_message_id=sent_message.message_id
    )


async def get_active_callback_message(
    callback: CallbackQuery,
    state: FSMContext,
    *allowed_states: State
) -> Message | None:
    """Проверяет состояние и актуальность кнопки."""

    current_state = await state.get_state()

    if allowed_states:
        valid_states = [
            item.state for item in allowed_states
        ]

        if current_state not in valid_states:
            await callback.answer(
                "Это действие уже неактуально."
            )
            return None

    if not isinstance(callback.message, Message):
        await callback.answer(
            "Сообщение недоступно."
        )
        return None

    if current_state is not None:
        data = await state.get_data()

        active_message_id = data.get(
            "active_message_id"
        )

        if callback.message.message_id != active_message_id:
            await callback.answer(
                "Используй кнопки последнего сообщения."
            )
            return None

    return callback.message


def format_project_summary(
    project_draft: dict
) -> str:
    """Формирует текст сводки проекта."""

    context = project_draft.get(
        "user_context", {}
    )

    experience = (
        context.get("experience_level")
        or "Не указано"
    )

    notes = context.get("notes") or "Не указано"

    return (
        "📋 Проверь информацию о проекте\n\n"
        f"Название: {project_draft['title']}\n\n"
        f"Описание: {project_draft['description']}\n\n"
        f"Уровень подготовки: {experience}\n"
        f"Трудности: {notes}\n\n"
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


async def show_dialog_step(
    message: Message,
    state: FSMContext
) -> None:
    """Получает ответ сервиса и отображает нужный экран."""

    data = await state.get_data()

    project_draft = data["project_draft"]
    history = data["conversation_history"]

    result = await collect_info(
        project_draft,
        history
    )

    collected_data = result["collected_data"]

    await state.update_data(
        project_draft=collected_data
    )

    if result["status"] == "need_info":
        question = result["message"]
        field = result["field"]

        history = history + [
            {
                "role": "assistant",
                "content": question,
            }
        ]

        await state.update_data(
            conversation_history=history,
            question_field=field
        )

        await state.set_state(
            ProjectCreation.waiting_for_answer
        )

        await send_prompt(
            message,
            state,
            f"❓ {question}",
            get_question_menu(field)
        )

    elif result["status"] == "ready_for_confirmation":
        await show_confirmation(
            message,
            state
        )

    else:
        await message.answer(
            "Не удалось продолжить опрос. "
            "Используй /cancel для отмены."
        )


async def process_question_answer(
    message: Message,
    state: FSMContext,
    answer: str
) -> None:
    """Добавляет ответ в историю и продолжает диалог."""

    data = await state.get_data()

    history = data["conversation_history"] + [
        {
            "role": "user",
            "content": answer,
        }
    ]

    await state.update_data(
        conversation_history=history
    )

    await show_dialog_step(
        message,
        state
    )


@router.message(CommandStart())
async def start_handler(
    message: Message,
    state: FSMContext
) -> None:
    """Обрабатывает команду /start."""

    await state.clear()

    await message.answer(
        WELCOME_TEXT,
        reply_markup=get_main_menu()
    )


@router.message(Command("menu"))
async def menu_handler(
    message: Message,
    state: FSMContext
) -> None:
    """Открывает главное меню."""

    await state.clear()

    await message.answer(
        "🏠 Главное меню",
        reply_markup=get_main_menu()
    )


@router.message(Command("help"))
async def help_command_handler(
    message: Message
) -> None:
    """Обрабатывает команду /help."""

    await message.answer(HELP_TEXT)


@router.message(Command("cancel"))
async def cancel_handler(
    message: Message,
    state: FSMContext
) -> None:
    """Отменяет текущее действие."""

    await state.clear()

    await message.answer(
        "Действие отменено.",
        reply_markup=get_main_menu()
    )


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
    await state.clear()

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

    await state.update_data(title=title)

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

    data = await state.get_data()

    project_draft = {
        "title": data["title"],
        "description": description,
    }

    conversation_history = [
        {
            "role": "user",
            "content": description,
        }
    ]

    await state.update_data(
        project_draft=project_draft,
        conversation_history=conversation_history,
        draft_edits=[],
        confirmed=False
    )

    await show_dialog_step(
        message,
        state
    )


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

    await process_question_answer(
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

    await process_question_answer(
        message,
        state,
        "Не знаю"
    )


@router.callback_query(F.data == "project:confirm")
async def confirm_project_handler(
    callback: CallbackQuery,
    state: FSMContext
) -> None:
    """Подтверждает собранные данные в тестовом режиме."""

    message = await get_active_callback_message(
        callback,
        state,
        ProjectCreation.waiting_for_confirmation
    )

    if message is None:
        return

    await callback.answer()

    data = await state.get_data()
    project_draft = data["project_draft"]

    await state.update_data(
        confirmed=True
    )

    await state.set_state(
        ProjectCreation.waiting_for_analysis
    )

    await message.edit_text(
        "✅ Исходные данные подтверждены!\n\n"
        f"Проект: {project_draft['title']}\n\n"
        "Данные готовы к передаче на анализ.\n\n"
        "Анализ проекта и создание подзадач "
        "будут добавлены следующим этапом.\n\n"
        "Тестовый режим: данные пока не сохранены "
        "в базе данных.",
        reply_markup=get_back_menu()
    )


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

    if field in ("title", "description"):
        current_value = project_draft.get(field)
    else:
        current_value = project_draft.get(
            "user_context", {}
        ).get(field)

    current_value = current_value or "Не указано"

    await state.update_data(
        editing_field=field
    )

    await state.set_state(
        ProjectCreation.waiting_for_edit_value
    )

    extra_hint = ""

    if field in ("experience_level", "notes"):
        extra_hint = (
            "\n\nЕсли не знаешь ответ, "
            "напиши «Не знаю»."
        )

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

    new_value = value

    if (
        field in ("experience_level", "notes")
        and value.casefold() == "не знаю"
    ):
        new_value = None

    updated_draft = await update_draft(
        data["project_draft"],
        field,
        new_value
    )

    draft_edits = data.get("draft_edits", []) + [
        {
            "field": field,
            "value": new_value,
        }
    ]

    await state.update_data(
        project_draft=updated_draft,
        draft_edits=draft_edits,
        confirmed=False,
        editing_field=None
    )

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
async def waiting_confirmation_handler(
    message: Message
) -> None:
    """Обрабатывает сообщения во время подтверждения."""

    await message.answer(
        "Проверь собранные данные и выбери действие "
        "с помощью кнопок под сводкой проекта."
    )


@router.message(ProjectCreation.choosing_field)
async def waiting_field_handler(
    message: Message
) -> None:
    """Напоминает о необходимости выбрать поле."""

    await message.answer(
        "Выбери поле для изменения "
        "с помощью кнопок."
    )


@router.message(ProjectCreation.waiting_for_analysis)
async def waiting_analysis_handler(
    message: Message
) -> None:
    """Обрабатывает сообщения после подтверждения."""

    await message.answer(
        "Исходные данные уже подтверждены.\n\n"
        "Анализ проекта пока в разработке.\n"
        "Используй /menu для возврата в меню."
    )


@router.message(
    StateFilter(
        ProjectCreation.waiting_for_title,
        ProjectCreation.waiting_for_description,
        ProjectCreation.waiting_for_answer,
        ProjectCreation.waiting_for_edit_value
    )
)
async def invalid_input_handler(
    message: Message
) -> None:
    """Обрабатывает неподходящий формат ввода."""

    await message.answer(
        "Пожалуйста, отправь обычное текстовое "
        "сообщение или используй /cancel для отмены."
    )


@router.callback_query(F.data == "project:list")
async def projects_handler(
    callback: CallbackQuery,
    state: FSMContext
) -> None:
    """Обрабатывает кнопку списка проектов."""

    message = await get_active_callback_message(
        callback,
        state
    )

    if message is None:
        return

    await callback.answer()
    await state.clear()

    await message.edit_text(
        "📁 Мои проекты\n\n"
        "Список проектов пока в разработке.",
        reply_markup=get_back_menu()
    )


@router.callback_query(F.data == "menu:help")
async def help_handler(
    callback: CallbackQuery,
    state: FSMContext
) -> None:
    """Отображает справочную информацию."""

    message = await get_active_callback_message(
        callback,
        state
    )

    if message is None:
        return

    await callback.answer()
    await state.clear()

    await message.edit_text(
        HELP_TEXT,
        reply_markup=get_back_menu()
    )


@router.callback_query(F.data == "menu:main")
async def back_to_menu_handler(
    callback: CallbackQuery,
    state: FSMContext
) -> None:
    """Возвращает пользователя в главное меню."""

    message = await get_active_callback_message(
        callback,
        state
    )

    if message is None:
        return

    await callback.answer()
    await state.clear()

    await message.edit_text(
        "🏠 Главное меню",
        reply_markup=get_main_menu()
    )
