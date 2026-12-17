"""Объединение роутеров Telegram-бота."""

from aiogram import F, Router

from .common import router as common_router
from .common import fallback_router
from .creation import router as creation_router
from .analysis import router as analysis_router
from .schedule import router as schedule_router
from .projects import router as projects_router


router = Router(name="telegram")

# Черновики привязаны к пользователю и доступны только в личной переписке.
router.message.filter(F.chat.type == "private")
router.callback_query.filter(F.message.chat.type == "private")

router.include_routers(
    common_router,
    creation_router,
    analysis_router,
    schedule_router,
    projects_router,
    fallback_router,
)