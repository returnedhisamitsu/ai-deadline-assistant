"""Состояния пользовательских диалогов."""

from aiogram.fsm.state import State, StatesGroup


class ProjectCreation(StatesGroup):
    """Состояния создания нового проекта."""

    waiting_for_title = State()
    waiting_for_description = State()
    waiting_for_answer = State()
    waiting_for_confirmation = State()
    choosing_field = State()
    waiting_for_edit_value = State()
    waiting_for_analysis = State()
    analysis_ready = State()
    waiting_for_schedule_confirmation = State()
    choosing_schedule_limit = State()
    entering_schedule_limit = State()
    calculating_schedule = State()
    schedule_accepted = State()
