
"""Обработчики Telegram-команд и сообщений."""

from aiogram import Router, F
from aiogram.filters import CommandStart, Command, StateFilter
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext

from bot.keyboards import (
    get_main_menu,
    get_back_menu,
    get_cancel_menu,
    get_question_menu,
)
from bot.states import ProjectCreation
from bot.mock_service import collect_info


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

        await message.answer(
            f"❓ {question}",
            reply_markup=get_question_menu(field)
        )

    elif result["status"] == "ready_for_confirmation":
        context = collected_data.get(
            "user_context", {}
        )

        experience = (
            context.get("experience_level")
            or "Не указано"
        )

        notes = context.get("notes") or "Не указано"

        await state.set_state(
            ProjectCreation.waiting_for_confirmation
        )

        await state.update_data(question_field=None)

        await message.answer(
            "📋 Предварительные данные проекта\n\n"
            f"Название: {collected_data['title']}\n\n"
            f"Описание: {collected_data['description']}\n\n"
            f"Уровень подготовки: {experience}\n"
            f"Трудности: {notes}\n\n"
            "✅ Тестовый опрос завершён.\n\n"
            "Подтверждение и сохранение проекта "
            "будут добавлены следующим этапом.",
            reply_markup=get_back_menu()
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

    await show_dialog_step(message, state)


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
            "Ты уже создаёшь проект.",
            show_alert=True
        )
        return

    await callback.answer()

    if isinstance(callback.message, Message):
        await state.set_state(
            ProjectCreation.waiting_for_title
        )

        await callback.message.edit_text(
            "➕ Создание проекта\n\n"
            "Шаг 1. Введи название проекта.\n\n"
            "Например: Подготовка к экзамену по Python",
            reply_markup=get_cancel_menu()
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

    if len(title) > 100:
        await message.answer(
            "Название должно содержать "
            "не более 100 символов."
        )
        return

    await state.update_data(title=title)

    await state.set_state(
        ProjectCreation.waiting_for_description
    )

    await message.answer(
        "✅ Название принято!\n\n"
        "Шаг 2. Опиши своё задание.\n\n"
        "Расскажи, что тебе необходимо сделать.",
        reply_markup=get_cancel_menu()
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
    """Получает описание и запускает уточняющий диалог."""

    description = (message.text or "").strip()

    if not description:
        await message.answer(
            "Описание не может быть пустым."
        )
        return

    if len(description) > 1500:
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
        conversation_history=conversation_history
    )

    await show_dialog_step(message, state)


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

    if (
        await state.get_state()
        != ProjectCreation.waiting_for_answer.state
    ):
        await callback.answer(
            "Этот вопрос уже неактуален."
        )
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

    if isinstance(callback.message, Message):
        await callback.message.edit_reply_markup(
            reply_markup=None
        )

        await process_question_answer(
            callback.message,
            state,
            "Не знаю"
        )


@router.message(
    ProjectCreation.waiting_for_confirmation
)
async def waiting_confirmation_handler(
    message: Message
) -> None:
    """Обрабатывает сообщения после завершения опроса."""

    await message.answer(
        "Опрос завершён. Подтверждение проекта "
        "пока в разработке.",
        reply_markup=get_back_menu()
    )


@router.message(
    StateFilter(
        ProjectCreation.waiting_for_title,
        ProjectCreation.waiting_for_description,
        ProjectCreation.waiting_for_answer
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

    await callback.answer()
    await state.clear()

    if isinstance(callback.message, Message):
        await callback.message.edit_text(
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

    await callback.answer()
    await state.clear()

    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            HELP_TEXT,
            reply_markup=get_back_menu()
        )


@router.callback_query(F.data == "menu:main")
async def back_to_menu_handler(
    callback: CallbackQuery,
    state: FSMContext
) -> None:
    """Возвращает пользователя в главное меню."""

    await callback.answer()
    await state.clear()

    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            "🏠 Главное меню",
            reply_markup=get_main_menu()
        )
