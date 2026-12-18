"""Клавиатуры и кнопки Telegram."""

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    WebAppInfo,
    ReplyKeyboardMarkup,
    KeyboardButton,
)

from config import get_mini_app_url


EDIT_FIELDS = {
    "deadline": "Дедлайн",
    "daily_available_minutes": "Минут в день",
    "available_weekdays": "Рабочие дни",
    "skills": "Навыки",
    "title": "Название",
    "description": "Описание",
    "experience_level": "Уровень подготовки",
    "notes": "Трудности",
}


def get_main_menu() -> InlineKeyboardMarkup:
    """Создаёт клавиатуру главного меню."""

    buttons = [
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
        ]
    ]

    mini_app_url = get_mini_app_url()

    if mini_app_url:
        buttons.append(
            [
                InlineKeyboardButton(
                    text="📊 Открыть Mini App",
                    web_app=WebAppInfo(
                        url=mini_app_url
                    )
                )
            ]
        )

    buttons.append(
        [
            InlineKeyboardButton(
                text="ℹ️ Помощь",
                callback_data="menu:help"
            )
        ]
    )

    return InlineKeyboardMarkup(
        inline_keyboard=buttons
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
                    callback_data="draft:cancel"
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
                    callback_data="draft:cancel"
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
                    callback_data="draft:cancel"
                )
            ]
        ]
    )


def get_edit_menu() -> InlineKeyboardMarkup:
    """Создаёт клавиатуру выбора поля."""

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
                    callback_data="draft:cancel"
                )
            ]
        ]
    )


def get_analysis_menu() -> InlineKeyboardMarkup:
    """Создаёт клавиатуру результата анализа."""

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📅 Получить расписание",
                    callback_data="schedule:create"
                )
            ],
            [
                InlineKeyboardButton(
                    text="⬅️ Главное меню",
                    callback_data="menu:main"
                )
            ]
        ]
    )


def get_schedule_menu(
    can_accept: bool
) -> InlineKeyboardMarkup:
    """Создаёт клавиатуру предложенного расписания."""

    buttons = []

    if can_accept:
        buttons.append(
            [
                InlineKeyboardButton(
                    text="✅ Принять расписание",
                    callback_data="schedule:confirm"
                )
            ]
        )

    buttons.extend([
        [
            InlineKeyboardButton(
                text="🔄 Изменить расписание",
                callback_data="schedule:change"
            )
        ],
        [
            InlineKeyboardButton(
                text="❌ Отменить",
                callback_data="menu:main"
            )
        ]
    ])

    return InlineKeyboardMarkup(
        inline_keyboard=buttons
    )


def get_schedule_limit_menu() -> InlineKeyboardMarkup:
    """Создаёт клавиатуру выбора дневного лимита."""

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="30 минут",
                    callback_data="schedule:limit:30"
                )
            ],
            [
                InlineKeyboardButton(
                    text="90 минут",
                    callback_data="schedule:limit:90"
                )
            ],
            [
                InlineKeyboardButton(
                    text="⬅️ Назад к расписанию",
                    callback_data="schedule:back"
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


def get_start_keyboard() -> ReplyKeyboardMarkup:
    """Создаёт постоянную кнопку запуска бота."""

    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="🚀 Старт")]],
        resize_keyboard=True,
        is_persistent=True,
    )
