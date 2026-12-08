"""Клавиатуры и кнопки Telegram."""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


EDIT_FIELDS = {
    "title": "Название",
    "description": "Описание",
    "experience_level": "Уровень подготовки",
    "notes": "Трудности",
}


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


def get_question_menu(field: str) -> InlineKeyboardMarkup:
    """Создаёт клавиатуру уточняющего вопроса."""

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🤷 Не знаю",
                    callback_data=f"project:unknown:{field}"
                )
            ],
            [
                InlineKeyboardButton(
                    text="❌ Отменить",
                    callback_data="menu:main"
                )
            ]
        ]
    )


def get_confirmation_menu() -> InlineKeyboardMarkup:
    """Создаёт клавиатуру подтверждения проекта."""

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Подтвердить",
                    callback_data="project:confirm"
                )
            ],
            [
                InlineKeyboardButton(
                    text="✏️ Изменить данные",
                    callback_data="project:edit"
                )
            ],
            [
                InlineKeyboardButton(
                    text="❌ Отменить",
                    callback_data="menu:main"
                )
            ]
        ]
    )


def get_edit_menu() -> InlineKeyboardMarkup:
    """Создаёт клавиатуру выбора поля для редактирования."""

    buttons = []

    for field, label in EDIT_FIELDS.items():
        buttons.append(
            [
                InlineKeyboardButton(
                    text=f"✏️ {label}",
                    callback_data=f"project:edit:{field}"
                )
            ]
        )

    buttons.append(
        [
            InlineKeyboardButton(
                text="⬅️ Назад к сводке",
                callback_data="project:summary"
            )
        ]
    )

    return InlineKeyboardMarkup(
        inline_keyboard=buttons
    )


def get_edit_input_menu() -> InlineKeyboardMarkup:
    """Создаёт клавиатуру во время изменения поля."""

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="⬅️ Назад к сводке",
                    callback_data="project:summary"
                )
            ],
            [
                InlineKeyboardButton(
                    text="❌ Отменить проект",
                    callback_data="menu:main"
                )
            ]
        ]
    )
