# Этот файл создан дополнительно для подключения планировщика и валидатора к базе данных
from datetime import date

from database import (
    get_project,
    get_tasks_by_project,
    save_schedule,
    get_schedule,
    confirm_schedule as confirm_schedule_in_db,
    reject_schedule as reject_schedule_in_db,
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





def confirm_schedule_for_user(schedule_id: int) -> bool:
    """Подтверждает расписание по запросу пользователя."""

    if schedule_id <= 0:
        raise ValueError("ID расписания должен быть положительным.")

    return confirm_schedule_in_db(schedule_id)


def reject_schedule_for_user(schedule_id: int) -> bool:
    """Отклоняет расписание по запросу пользователя."""

    if schedule_id <= 0:
        raise ValueError("ID расписания должен быть положительным.")

    return reject_schedule_in_db(schedule_id)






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


