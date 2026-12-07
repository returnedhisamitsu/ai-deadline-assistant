"""Обработчики Telegram-команд и сообщений."""

# Здесь находится взаимодействие с пользователем.
# Бизнес-логику планирования и прямые запросы к AI API сюда не помещаем.

from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message


router = Router()


@router.message(CommandStart())
async def start_handler(message: Message) -> None:
    """Обрабатывает команду /start."""

    await message.answer(
        "👋 Привет!\n\n"
        "Я AI Deadline Assistant — твой интеллектуальный "
        "помощник в планировании учебной деятельности.\n\n"
        "Я помогу тебе:\n"
        "📋 Разбить задание на подзадачи\n"
        "📅 Составить расписание до дедлайна\n"
        "📊 Отслеживать прогресс\n"
        "🔄 Адаптировать учебный план"
    )
