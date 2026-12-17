# Этот файл создан дополнительно для подключения планировщика и валидатора к базе данных
from datetime import date

from database import (
    get_project,
    get_tasks_by_project,
    save_schedule,
    get_schedule,
    get_task,
    get_next_schedule_id,
    update_task,
    update_project,
    get_project_for_user,
)
from models import Schedule
from services.progress import (
    update_task_progress_and_save,
    update_project_status,
)
from services.planner import create_schedule, reschedule_schedule
from services.schedule_validator import validate_schedule
from contextlib import closing, contextmanager
from database import get_connection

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

    # 3. Создаём расписание с помощью планировщика.
    schedule = create_schedule(
        project=project,
        tasks=tasks,
        start_date=start_date,
        schedule_id=schedule_id,
    )

    # 3.1. Устанавливаем статус ожидания подтверждения.
    schedule.status = "pending"

    # 4. Проверяем расписание.
    errors = validate_schedule(
        project=project,
        tasks=tasks,
        schedule=schedule,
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

    # 3. Создаём новое расписание.
    schedule = reschedule_schedule(
        project=project,
        tasks=tasks,
        start_date=start_date,
        schedule_id=schedule_id,
    )

    # 3.1. Новое расписание ожидает подтверждения пользователя.
    schedule.status = "pending"

    # 4. Проверяем новое расписание.
    errors = validate_schedule(
        project=project,
        tasks=tasks,
        schedule=schedule,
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


def update_progress_and_reschedule(
    project_id: int,
    task_id: int,
    remaining_minutes: int,
    user_id: int,
    start_date: date | None = None,
) -> Schedule:
    """Обновляет прогресс, статус проекта и создаёт расписание."""

    # 1. Проверяем существование проекта.
    if user_id <= 0:
        raise ValueError("ID пользователя должен быть положительным.")

    project = get_project_for_user(project_id, user_id)

    if project is None:
        raise ValueError(f"Проект {project_id} не найден или у пользователя нет к нему доступа.")

    # 2. Получаем задачу.
    task = get_task(task_id)

    if task is None:
        raise ValueError(f"Задача {task_id} не найдена.")

    # 3. Проверяем принадлежность задачи проекту.
    if task.project_id != project_id:
        raise ValueError("Задача не принадлежит указанному проекту.")

    # 4. Сохраняем исходные состояния.
    original_task = task.model_copy(deep=True)
    original_project = project.model_copy(deep=True)

    try:
        # 5. Обновляем прогресс задачи.
        update_task_progress_and_save(
            task,
            remaining_minutes,
        )

        # 6. Создаём новое расписание.
        new_schedule_id = get_next_schedule_id()

        new_schedule = reschedule_and_save_schedule(
            project_id=project_id,
            schedule_id=new_schedule_id,
            start_date=start_date,
        )

        # 7. Обновляем статус проекта.
        update_project_status(project_id, user_id)

        return new_schedule

    except Exception:
        # 8. Восстанавливаем исходное состояние задачи.
        update_task(original_task)

        # 9. Восстанавливаем исходный статус проекта.
        update_project(original_project, user_id)

        # 10. Передаём ошибку дальше.
        raise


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
    return project, tasks


def propose_schedule(project_id: int, user_id: int, daily_limit: int | None = None) -> dict:
    """Создаёт новый вариант, не меняя активное расписание и настройки проекта."""
    with _schedule_transaction() as connection:
        project, tasks = _owned_project(project_id, user_id, daily_limit)
        schedule = create_schedule(project, tasks)
        errors = validate_schedule(project, tasks, schedule)
        if errors:
            raise ValueError('\n'.join(errors))
        connection.execute("UPDATE schedules SET status='rejected' WHERE project_id=? AND status='pending'", (project_id,))
        cursor = connection.execute("INSERT INTO schedules(project_id,status) VALUES (?, 'pending')", (project_id,))
        schedule.id = cursor.lastrowid
        connection.executemany('INSERT INTO schedule_items(schedule_id,task_id,scheduled_date,planned_minutes) VALUES (?,?,?,?)', [(schedule.id, item.task_id, item.scheduled_date.isoformat(), item.planned_minutes) for item in schedule.items])
        return {'project': project.model_dump(mode='json'), 'tasks': [task.model_dump(mode='json') for task in tasks], 'schedule': schedule.model_dump(mode='json'), 'validation_status': 'valid'}


def confirm_schedule_for_user(schedule_id: int, user_id: int, daily_limit: int | None = None) -> bool:
    """Повторно проверяет вариант и атомарно активирует его вместе с проектом."""
    with _schedule_transaction() as connection:
        schedule = get_schedule(schedule_id)
        if schedule is None or schedule.status != 'pending':
            return False
        project, tasks = _owned_project(schedule.project_id, user_id, daily_limit)
        errors = validate_schedule(project, tasks, schedule)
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
