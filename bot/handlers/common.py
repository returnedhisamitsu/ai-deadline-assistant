"""Основные команды, навигация и обработка некорректного ввода."""

from services import conversation_service as dialog
from aiogram import Router, F
from aiogram.filters import CommandStart, Command, StateFilter
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext

from bot.keyboards import get_main_menu, get_back_menu, get_start_keyboard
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
    "/help — справка\n"
    "/cancel — отмена текущего действия и удаление открытого черновика\n"
    "/menu — сохранить черновик. Для продолжения выбери «Создать проект»."
)


@router.message(CommandStart())
@router.message(F.text == "🚀 Старт")
async def start_handler(
    message: Message,
    state: FSMContext
) -> None:
    """Обрабатывает команду /start и кнопку запуска."""

    await state.clear()

    await message.answer(
        "🚀 Бот запущен!",
        reply_markup=get_start_keyboard()
    )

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


async def cancel_active_draft(state: FSMContext) -> bool:
    data = await state.get_data()
    if data.get("draft_id") and not data.get("confirmed"):
        try:
            await dialog.cancel_dialog(state.key.user_id, data["draft_id"])
        except dialog.ConversationError:
            return False
    await state.clear()
    return True


@router.callback_query(F.data == "draft:cancel")
async def cancel_draft_handler(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    if not data.get("draft_id") or data.get("confirmed"):
        await callback.answer("Кнопка больше неактуальна.")
        return
    message = await get_active_callback_message(callback, state)
    if message is None:
        return
    if not await cancel_active_draft(state):
        await callback.answer("Не удалось удалить черновик. Повтори попытку.")
        return
    await callback.answer()
    await message.edit_text("Создание отменено.", reply_markup=get_main_menu())


@router.message(Command("cancel"))
async def cancel_handler(
    message: Message,
    state: FSMContext
) -> None:
    """Отменяет текущее действие."""

    if not await cancel_active_draft(state):
        await message.answer("Не удалось удалить черновик. Повтори /cancel.")
        return

    await message.answer(
        "Действие отменено.",
        reply_markup=get_main_menu()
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
