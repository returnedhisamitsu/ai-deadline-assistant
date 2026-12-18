"""Общие вспомогательные функции Telegram-бота."""

from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
)
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State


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
