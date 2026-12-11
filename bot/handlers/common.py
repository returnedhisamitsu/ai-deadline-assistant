"""Основные команды, навигация и обработка некорректного ввода."""

from aiogram import Router, F
from aiogram.filters import CommandStart, Command, StateFilter
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext

from bot.keyboards import get_main_menu, get_back_menu
from bot.states import ProjectCreation
from .utils import get_active_callback_message


router = Router(name="common")
fallback_router = Router(name="fallback")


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


@fallback_router.message(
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
