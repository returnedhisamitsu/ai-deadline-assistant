from datetime import datetime, timezone

from aiogram.utils.web_app import safe_parse_webapp_init_data

from config import get_telegram_bot_token


MAX_AUTH_AGE_SECONDS = 3600
MAX_FUTURE_SECONDS = 30


def get_authenticated_user_id(
    init_data: str,
) -> int | None:
    """Проверяет Telegram InitData и возвращает ID пользователя."""

    if not init_data:
        return None

    token = get_telegram_bot_token()

    try:
        data = safe_parse_webapp_init_data(
            token=token,
            init_data=init_data,
        )

        if data.user is None or data.user.id <= 0:
            return None

        now = datetime.now(timezone.utc)

        age = (
            now - data.auth_date
        ).total_seconds()

        if age > MAX_AUTH_AGE_SECONDS:
            return None

        if age < -MAX_FUTURE_SECONDS:
            return None

        return data.user.id

    except (ValueError, TypeError, OverflowError, OSError):
        return None