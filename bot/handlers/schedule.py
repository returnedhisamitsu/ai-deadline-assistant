"""Реальное расписание проекта из SQLite."""
import asyncio
import logging
from collections import defaultdict
from datetime import date

from aiogram import Router, F
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from bot.keyboards import get_back_menu
from bot.states import ProjectCreation
from services import schedule_service as service
from services.duration import parse_daily_limit
from .analysis import format_duration
from .utils import send_prompt, get_active_callback_message

router = Router(name='schedule')
logger = logging.getLogger(__name__)


def menu(can_accept=False, choosing=False):
    buttons = []
    if choosing:
        buttons.extend([[InlineKeyboardButton(text=f'{n} минут', callback_data=f'schedule:limit:{n}')] for n in (30, 60, 90, 120, 180, 240)])
        buttons.append([InlineKeyboardButton(text='✏️ Своё время', callback_data='schedule:custom')])
        buttons.append([InlineKeyboardButton(text='Назад', callback_data='schedule:back')])
    else:
        if can_accept:
            buttons.append([InlineKeyboardButton(text='Принять расписание', callback_data='schedule:confirm')])
        buttons.append([InlineKeyboardButton(text='Изменить дневной лимит', callback_data='schedule:change')])
    buttons.append([InlineKeyboardButton(text='Отклонить и выйти', callback_data='schedule:reject')])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def format_schedule(view):
    project, schedule = view['project'], view['schedule']
    titles = {t['id']: t['title'] for t in view['tasks']}
    days = defaultdict(list)
    for item in schedule['items']:
        days[item['scheduled_date']].append(item)
    lines = ['📅 Предлагаемое расписание', project['title'], f"Номер варианта: {schedule['id']}", f"Дедлайн: {date.fromisoformat(project['deadline']):%d.%m.%Y}", f"Дневной лимит: {format_duration(project['daily_available_minutes'])}"]
    for day, items in sorted(days.items()):
        lines.append(f'\n📆 {date.fromisoformat(day):%d.%m.%Y}')
        for item in items:
            lines.append(f"• {titles[item['task_id']]} — {format_duration(item['planned_minutes'])}")
        lines.append(f"Всего: {format_duration(sum(i['planned_minutes'] for i in items))}")
    lines.append('\nПринять расписание?')
    return '\n'.join(lines)


async def show_current_schedule(message, state):
    data = await state.get_data()
    view = data.get('schedule_view')
    error = data.get('schedule_error')
    text = error or (format_schedule(view) if view else 'Выбери дневной лимит для генерации.')
    await state.set_state(ProjectCreation.waiting_for_schedule_confirmation)
    while len(text) > 3500:
        await message.answer(text[:3500], parse_mode=None)
        text = text[3500:]
    # send_prompt сохраняет ID актуальной клавиатуры.
    await send_prompt(message, state, text, menu(bool(view and not error)))


async def generate_schedule(message, state, user_id, daily_limit=None):
    data = await state.get_data()
    project_id = data.get('project_id')
    if not project_id:
        await message.answer('Сначала подтверди проект и выполни анализ.')
        return
    await state.set_state(ProjectCreation.calculating_schedule)
    try:
        view = await asyncio.to_thread(service.propose_schedule, project_id, user_id, daily_limit)
    except ValueError as exc:
        changes = dict(schedule_error=str(exc))
    except Exception:
        logger.exception('Ошибка генерации расписания')
        changes = dict(schedule_error='Не удалось создать расписание. Попробуй снова.')
    else:
        changes = dict(schedule_view=view, schedule_error=None)
    if (await state.get_data()).get("project_id") != project_id:
        return
    await state.update_data(**changes)
    await show_current_schedule(message, state)


@router.callback_query(F.data == 'schedule:create')
async def create_schedule_handler(callback: CallbackQuery, state: FSMContext):
    message = await get_active_callback_message(callback, state, ProjectCreation.analysis_ready)
    if message is None:
        return
    await callback.answer()
    await generate_schedule(message, state, callback.from_user.id)


@router.callback_query(F.data == 'schedule:change')
async def change_schedule_handler(callback: CallbackQuery, state: FSMContext):
    message = await get_active_callback_message(
        callback, state, ProjectCreation.waiting_for_schedule_confirmation,
        ProjectCreation.entering_schedule_limit,
    )
    if message is None:
        return
    await callback.answer()
    await state.set_state(ProjectCreation.choosing_schedule_limit)
    await send_prompt(message, state, 'Выбери новый дневной лимит:', menu(choosing=True))


@router.callback_query(F.data == "schedule:custom")
async def custom_limit_handler(callback: CallbackQuery, state: FSMContext):
    message = await get_active_callback_message(callback, state, ProjectCreation.choosing_schedule_limit)
    if message is None:
        return
    await callback.answer()
    await state.set_state(ProjectCreation.entering_schedule_limit)
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⬅️ К выбору времени", callback_data="schedule:change")],
        [InlineKeyboardButton(text="Отклонить и выйти", callback_data="schedule:reject")],
    ])
    await send_prompt(
        message, state,
        "Сколько времени в день ты можешь выделить на проект?\n\n"
        "Например, 6 часов, 5 ч 30 мин, 5:30 или 330 мин. "
        "Число без единиц означает часы. Максимум — 24 часа в день.",
        keyboard,
    )


@router.message(ProjectCreation.entering_schedule_limit)
async def custom_limit_input(message: Message, state: FSMContext):
    try:
        minutes = parse_daily_limit(message.text or "")
    except ValueError as error:
        await message.answer(str(error))
        return
    await generate_schedule(message, state, state.key.user_id, minutes)


@router.callback_query(F.data.in_({f'schedule:limit:{n}' for n in (30,60,90,120,180,240)}))
async def schedule_limit_handler(callback: CallbackQuery, state: FSMContext):
    message = await get_active_callback_message(callback, state, ProjectCreation.choosing_schedule_limit)
    if message is None:
        return
    await callback.answer()
    await generate_schedule(message, state, callback.from_user.id, int(callback.data.split(':')[-1]))


@router.callback_query(F.data == 'schedule:back')
async def back_to_schedule_handler(callback: CallbackQuery, state: FSMContext):
    message = await get_active_callback_message(callback, state, ProjectCreation.choosing_schedule_limit)
    if message is None:
        return
    await callback.answer()
    await show_current_schedule(message, state)


@router.callback_query(F.data == 'schedule:confirm')
async def confirm_schedule_handler(callback: CallbackQuery, state: FSMContext):
    message = await get_active_callback_message(callback, state, ProjectCreation.waiting_for_schedule_confirmation)
    if message is None:
        return
    await callback.answer()
    data = await state.get_data()
    view = data.get('schedule_view')
    if not view or data.get('schedule_error'):
        return
    try:
        accepted = await asyncio.to_thread(service.confirm_schedule_for_user, view['schedule']['id'], callback.from_user.id)
    except ValueError as exc:
        await message.answer(str(exc))
        return
    except Exception:
        logger.exception('Ошибка подтверждения')
        await message.answer('Не удалось подтвердить расписание.')
        return
    if not accepted:
        await message.answer('Этот вариант уже обработан или недоступен.')
        return
    await state.set_state(ProjectCreation.schedule_accepted)
    await send_prompt(message, state, '✅ Расписание принято и сохранено. Проект доступен в разделе «Мои проекты».', get_back_menu())


@router.callback_query(F.data == 'schedule:reject')
async def reject_schedule_handler(callback: CallbackQuery, state: FSMContext):
    message = await get_active_callback_message(callback, state, ProjectCreation.waiting_for_schedule_confirmation, ProjectCreation.choosing_schedule_limit, ProjectCreation.entering_schedule_limit)
    if message is None:
        return
    await callback.answer()
    view = (await state.get_data()).get('schedule_view')
    try:
        if view:
            await asyncio.to_thread(service.reject_schedule_for_user, view['schedule']['id'], callback.from_user.id)
    except Exception:
        logger.exception('Ошибка отклонения')
        await message.answer('Не удалось отклонить расписание. Повтори попытку.')
        return
    await state.clear()
    await message.answer('Вариант отклонён. Проект сохранён.', reply_markup=get_back_menu())


@router.message(StateFilter(ProjectCreation.waiting_for_schedule_confirmation, ProjectCreation.choosing_schedule_limit, ProjectCreation.schedule_accepted))
async def waiting_schedule_handler(message: Message):
    await message.answer('Используй кнопки последнего сообщения или /menu.')
