"""Обработчики Telegram-команд и сообщений."""

from aiogram import Router, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery

from bot.keyboards import get_main_menu, get_back_menu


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
    "/help — справка"
)


@router.message(CommandStart())
async def start_handler(message: Message) -> None:
    """Обрабатывает команду /start."""

    await message.answer(
        WELCOME_TEXT,
        reply_markup=get_main_menu()
    )


@router.message(Command("menu"))
async def menu_handler(message: Message) -> None:
    """Открывает главное меню."""

    await message.answer(
        "🏠 Главное меню",
        reply_markup=get_main_menu()
    )


@router.message(Command("help"))
async def help_command_handler(message: Message) -> None:
    """Обрабатывает команду /help."""

    await message.answer(
        HELP_TEXT,
        reply_markup=get_back_menu()
    )


@router.callback_query(F.data == "project:create")
async def create_project_handler(callback: CallbackQuery) -> None:
    """Обрабатывает кнопку создания проекта."""

    await callback.answer()

    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            "➕ Создание проекта\n\n"
            "Создание проекта пока в разработке.",
            reply_markup=get_back_menu()
        )


@router.callback_query(F.data == "project:list")
async def projects_handler(callback: CallbackQuery) -> None:
    """Обрабатывает кнопку списка проектов."""

    await callback.answer()

    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            "📁 Мои проекты\n\n"
            "Список проектов пока в разработке.",
            reply_markup=get_back_menu()
        )


@router.callback_query(F.data == "menu:help")
async def help_handler(callback: CallbackQuery) -> None:
    """Обрабатывает кнопку помощи."""

    await callback.answer()

    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            HELP_TEXT,
            reply_markup=get_back_menu()
        )


@router.callback_query(F.data == "menu:main")
async def back_to_menu_handler(callback: CallbackQuery) -> None:
    """Возвращает пользователя в главное меню."""

    await callback.answer()

    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            "🏠 Главное меню",
            reply_markup=get_main_menu()
        )
