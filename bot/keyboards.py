"""Клавиатуры и кнопки Telegram."""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def get_main_menu() -> InlineKeyboardMarkup:
    """Создаёт клавиатуру главного меню."""

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="➕ Создать проект",
                    callback_data="project:create"
                )
            ],
            [
                InlineKeyboardButton(
                    text="📁 Мои проекты",
                    callback_data="project:list"
                )
            ],
            [
                InlineKeyboardButton(
                    text="ℹ️ Помощь",
                    callback_data="menu:help"
                )
            ]
        ]
    )


def get_back_menu() -> InlineKeyboardMarkup:
    """Создаёт кнопку возврата в главное меню."""

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="⬅️ Главное меню",
                    callback_data="menu:main"
                )
            ]
        ]
    )


def get_cancel_menu() -> InlineKeyboardMarkup:
    """Создаёт кнопку отмены текущего действия."""

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="❌ Отменить",
                    callback_data="menu:main"
                )
            ]
        ]
    )


