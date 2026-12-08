"""Состояния пользовательских диалогов."""

from aiogram.fsm.state import State, StatesGroup


class ProjectCreation(StatesGroup):
    """Состояния создания нового проекта."""

    waiting_for_title = State()
    waiting_for_description = State()
    waiting_for_answer = State()
    waiting_for_confirmation = State()