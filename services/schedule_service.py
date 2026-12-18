# Этот файл создан дополнительно для подключения планировщика и валидатора к базе данных
from contextlib import closing, contextmanager
from datetime import date

from database import (
    get_project,
    get_active_schedule,
    occupied_minutes,
    get_tasks_by_project,
    save_schedule,
    get_schedule,
    get_connection,
    store_project_progress,
    get_project_for_user,
)
from models import Schedule
from services.progress import update_task_progress
from services.planner import CapacityError, create_schedule, reschedule_schedule
from services.schedule_validator import validate_schedule


def create_and_save_schedule(
    project_id: int,
    schedule_id: int,
    start_date: date | None = None,
) -> Schedule:
    """Создаёт, проверяет и сохраняет расписание проекта."""

    # 1. Загружаем проект из SQLite.
    project = get_project(project_id)

    if project is None:
        raise ValueError(f"Проект {project_id} не найден.")

    # 2. Загружаем все задачи этого проекта.
    tasks = get_tasks_by_project(project_id)
    occupied = occupied_minutes(project_id)

    # 3. Создаём расписание с помощью планировщика.
    schedule = create_schedule(
        project=project,
        tasks=tasks,
        start_date=start_date,
        schedule_id=schedule_id,
        occupied=occupied,
    )

    # 3.1. Устанавливаем статус ожидания подтверждения.
    schedule.daily_limit = project.daily_available_minutes
    schedule.status = "pending"

    # 4. Проверяем расписание.
    errors = validate_schedule(
        project=project,
        tasks=tasks,
        schedule=schedule,
        occupied=occupied,
    )

    # Если есть ошибки, запрещаем сохранение.
    if errors:
        error_message = "\n".join(errors)
        raise ValueError(
            f"Расписание не прошло проверку:\n{error_message}"
        )

    # 5. Сохраняем проверенное расписание.
    save_schedule(schedule)

    # 6. Повторно загружаем расписание из SQLite.
    saved_schedule = get_schedule(schedule_id)

    if saved_schedule is None:
        raise RuntimeError("Не удалось прочитать сохранённое расписание.")

    return saved_schedule




def reschedule_and_save_schedule(
    project_id: int,
    schedule_id: int,
    start_date: date | None = None,
) -> Schedule:
    """Создаёт новое расписание на основе актуального прогресса задач."""

    # 1. Загружаем проект из SQLite.
    project = get_project(project_id)

    if project is None:
        raise ValueError(f"Проект {project_id} не найден.")

    # 2. Загружаем актуальные задачи проекта.
    tasks = get_tasks_by_project(project_id)
    occupied = occupied_minutes(project_id)

    # 3. Создаём новое расписание.
    schedule = reschedule_schedule(
        project=project,
        tasks=tasks,
        start_date=start_date,
        schedule_id=schedule_id,
        occupied=occupied,
    )

    # 3.1. Новое расписание ожидает подтверждения пользователя.
    schedule.daily_limit = project.daily_available_minutes
    schedule.status = "pending"

    # 4. Проверяем новое расписание.
    errors = validate_schedule(
        project=project,
        tasks=tasks,
        schedule=schedule,
        occupied=occupied,
    )

    if errors:
        error_message = "\n".join(errors)
        raise ValueError(
            f"Новое расписание не прошло проверку:\n{error_message}"
        )

    # 5. Сохраняем новое расписание.
    # Старое активное расписание автоматически архивируется.
    save_schedule(schedule)

    # 6. Проверяем сохранение, повторно загружая расписание.
    saved_schedule = get_schedule(schedule_id)

    if saved_schedule is None:
        raise RuntimeError(
            "Не удалось прочитать новое расписание из SQLite."
        )

    return saved_schedule


class ProgressError(ValueError):
    """Сообщение для пользователя о недоступной операции."""


def replan_project(user_id: int, project_id: int, start_date: date | None = None) -> Schedule:
    """Перестраивает активный план без изменения задач."""
    return _apply_progress(user_id, project_id, None, 0, start_date)


def update_progress_and_reschedule(
    project_id: int,
    task_id: int,
    remaining_minutes: int,
    user_id: int,
    start_date: date | None = None,
) -> Schedule | None:
    """Возвращает новый план или None, если проект завершён или срок слишком близок."""
    return _apply_progress(user_id, project_id, task_id, remaining_minutes, start_date)


@contextmanager
def _schedule_transaction():
    with closing(get_connection()) as connection:
        connection.execute('BEGIN IMMEDIATE')
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise


def _owned_project(project_id, user_id, daily_limit=None):
    project = get_project_for_user(project_id, user_id)
    if project is None:
        raise ValueError('Проект не найден или недоступен.')
    if daily_limit is not None:
        if not 1 <= daily_limit <= 1440:
            raise ValueError('Дневной лимит должен быть от 1 до 1440 минут.')
        project.daily_available_minutes = daily_limit
    tasks = get_tasks_by_project(project_id)
    if not tasks:
        raise ValueError('Сначала необходимо сохранить задачи AI-анализа.')
    if project.status == "completed" or not any(
        t.status != "completed" and t.remaining_estimated_minutes > 0 for t in tasks
    ):
        raise ValueError("Все задачи выполнены. Расписание больше не требуется.")
    return project, tasks


def propose_schedule(project_id: int, user_id: int, daily_limit: int | None = None) -> dict:
    """Создаёт новый вариант, не меняя активное расписание и настройки проекта."""
    with _schedule_transaction() as connection:
        project, tasks = _owned_project(project_id, user_id, daily_limit)
        occupied = occupied_minutes(project.id, connection)
        schedule = create_schedule(project, tasks, occupied=occupied)
        errors = validate_schedule(project, tasks, schedule, occupied=occupied)
        if errors:
            raise ValueError('\n'.join(errors))
        connection.execute("UPDATE schedules SET status='rejected' WHERE project_id=? AND status='pending'", (project_id,))
        schedule.daily_limit = project.daily_available_minutes
        cursor = connection.execute(
            "INSERT INTO schedules(project_id, status, daily_limit) VALUES (?, 'pending', ?)",
            (project_id, schedule.daily_limit),
        )
        schedule.id = cursor.lastrowid
        connection.executemany('INSERT INTO schedule_items(schedule_id,task_id,scheduled_date,planned_minutes) VALUES (?,?,?,?)', [(schedule.id, item.task_id, item.scheduled_date.isoformat(), item.planned_minutes) for item in schedule.items])
        return {'project': project.model_dump(mode='json'), 'tasks': [task.model_dump(mode='json') for task in tasks], 'schedule': schedule.model_dump(mode='json'), 'validation_status': 'valid'}


def confirm_schedule_for_user(schedule_id: int, user_id: int, daily_limit: int | None = None) -> bool:
    """Повторно проверяет вариант и атомарно активирует его вместе с проектом."""
    with _schedule_transaction() as connection:
        schedule = get_schedule(schedule_id)
        if schedule is None or schedule.status != 'pending':
            return False
        # У предложений до миграции лимит не сохранялся.
        limit = schedule.daily_limit if schedule.daily_limit is not None else daily_limit
        project, tasks = _owned_project(schedule.project_id, user_id, limit)
        occupied = occupied_minutes(project.id, connection)
        errors = validate_schedule(project, tasks, schedule, occupied=occupied)
        if not schedule.items:
            raise ValueError("Нельзя подтвердить пустое расписание.")
        if any(item.scheduled_date < date.today() for item in schedule.items):
            errors.append('Расписание устарело. Создай новый вариант.')
        if errors:
            raise ValueError('\n'.join(errors))
        connection.execute("UPDATE schedules SET status='archived' WHERE project_id=? AND status='active'", (project.id,))
        connection.execute("UPDATE schedules SET status='active' WHERE id=?", (schedule_id,))
        status = 'completed' if all(t.status == 'completed' or t.remaining_estimated_minutes == 0 for t in tasks) else 'active'
        connection.execute('UPDATE projects SET status=?, daily_available_minutes=? WHERE id=? AND user_id=?', (status, project.daily_available_minutes, project.id, user_id))
        return True


def reject_schedule_for_user(schedule_id: int, user_id: int) -> bool:
    with _schedule_transaction() as connection:
        cursor = connection.execute("UPDATE schedules SET status='rejected' WHERE id=? AND status='pending' AND project_id IN (SELECT id FROM projects WHERE user_id=?)", (schedule_id, user_id))
        return cursor.rowcount == 1

def _plan_items(schedule: Schedule):
    """Порядок строк SQLite и номер версии не влияют на распределение работы."""
    return sorted((item.scheduled_date, item.task_id, item.planned_minutes)
                  for item in schedule.items)


def _apply_progress(user_id: int, project_id: int, task_id: int | None,
                    remaining_minutes: int, start_date: date | None) -> Schedule | None:
    if user_id <= 0 or project_id <= 0:
        raise ProgressError("Проект недоступен.")
    with closing(get_connection()) as connection, connection:
        # До чтения блокируем параллельную запись, включая двойной клик.
        connection.execute("BEGIN IMMEDIATE")
        project = get_project_for_user(project_id, user_id)
        if project is None:
            raise ProgressError("Проект недоступен.")
        tasks = get_tasks_by_project(project_id)
        if not tasks:
            raise ProgressError("В проекте ещё нет задач.")
        task = None
        if task_id is not None:
            task = next((t for t in tasks if t.id == task_id), None)
            if task is None:
                raise ProgressError("Эта задача не относится к проекту.")
            if task.status == "completed":
                raise ProgressError("Задача уже выполнена.")
            done = {t.id for t in tasks if t.status == "completed"}
            if remaining_minutes == 0 and not done.issuperset(task.depends_on):
                raise ProgressError("Сначала выполни задачи, от которых зависит эта.")
            update_task_progress(task, remaining_minutes)

        finished = all(t.status == "completed" for t in tasks)
        schedule = None
        if finished:
            if task is None:
                raise ProgressError("Все задачи уже выполнены.")
            project.status = "completed"
        else:
            project.status = "active"
            occupied = occupied_minutes(project.id, connection)
            try:
                schedule = reschedule_schedule(project, tasks, start_date=start_date, occupied=occupied)
            except CapacityError as exc:
                if task is None:
                    raise ProgressError("До дедлайна не хватает времени. Расписание не изменено.") from exc
                # Сохраняем факт выполнения даже при просроченном дедлайне.
            if schedule is not None:
                errors = validate_schedule(project, tasks, schedule, occupied=occupied)
                if errors:
                    raise ValueError(" ".join(errors))

        if task is None and schedule is not None:
            active = get_active_schedule(project_id)
            if (active is not None
                    and active.daily_limit == project.daily_available_minutes
                    and _plan_items(active) == _plan_items(schedule)):
                # Повторное нажатие не должно архивировать план и отклонять предложения.
                return active

        store_project_progress(connection, project, task, schedule)
        return schedule
