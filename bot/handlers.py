"""Обработчики Telegram-команд и сообщений."""

from aiogram import Router, F
from aiogram.filters import CommandStart, Command, StateFilter
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext

from bot.keyboards import (
    get_main_menu,
    get_back_menu,
    get_cancel_menu,
)
from bot.states import ProjectCreation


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
    """Получает описание проекта."""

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

    await state.update_data(description=description)

    project_data = await state.get_data()

    await message.answer(
        "📋 Предварительные данные проекта\n\n"
        f"Название: {project_data['title']}\n\n"
        f"Описание: {project_data['description']}\n\n"
        "✅ Данные успешно получены.\n\n"
        "Это тестовый режим. Проект пока "
        "не сохраняется в базе данных.",
        reply_markup=get_back_menu()
    )

    await state.clear()


@router.message(
    StateFilter(
        ProjectCreation.waiting_for_title,
        ProjectCreation.waiting_for_description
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
