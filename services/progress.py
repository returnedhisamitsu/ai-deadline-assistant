from datetime import date
from database import (
    update_task,
    get_project,
    update_project,
    get_tasks_by_project,
    get_project_for_user,
)
from models import Task


def update_task_progress(
    task: Task,
    remaining_minutes: int,
) -> Task:

    if remaining_minutes < 0:
        raise ValueError("Оставшееся время не может быть отрицательным.")

    if remaining_minutes > task.estimated_minutes:
        raise ValueError("Оставшееся время не может превышать первоначальную оценку.")

    task.remaining_estimated_minutes = remaining_minutes

    if remaining_minutes == 0:
        task.status = "completed"
        task.completed_at = date.today()
    else:
        task.status = "pending"
        task.completed_at = None

    return task



def update_task_progress_and_save(
    task: Task,
    remaining_minutes: int,
) -> Task:
    """Обновляет прогресс задачи и сохраняет его в SQLite."""

    task = update_task_progress(task, remaining_minutes)

    update_task(task)

    return task





def calculate_project_progress(tasks: list[Task]) -> float:
    """Рассчитывает общий взвешенный прогресс проекта."""

    if not tasks:
        return 0.0

    total_estimated_minutes = 0
    total_remaining_minutes = 0

    for task in tasks:
        if task.estimated_minutes <= 0:
            raise ValueError(
                f"У задачи {task.id} первоначальная оценка "
                "должна быть положительной."
            )

        if task.remaining_estimated_minutes < 0:
            raise ValueError(
                f"У задачи {task.id} оставшееся время "
                "не может быть отрицательным."
            )

        if task.remaining_estimated_minutes > task.estimated_minutes:
            raise ValueError(
                f"У задачи {task.id} оставшееся время "
                "превышает первоначальную оценку."
            )

        total_estimated_minutes += task.estimated_minutes
        total_remaining_minutes += task.remaining_estimated_minutes

    completed_minutes = (
        total_estimated_minutes - total_remaining_minutes
    )

    progress = completed_minutes / total_estimated_minutes * 100

    return round(progress, 2)




def update_project_status(
    project_id: int,
    user_id: int,
) -> str:
    """Автоматически обновляет статус проекта по состоянию задач."""

    if user_id <= 0:
        raise ValueError("ID пользователя должен быть положительным.")

    project = get_project_for_user(project_id, user_id)

    if project is None:
        raise ValueError(
            "Проект не найден или у пользователя нет к нему доступа."
        )

    tasks = get_tasks_by_project(project_id)

    if not tasks:
        return project.status

    all_completed = all(
        task.status == "completed"
        or task.remaining_estimated_minutes == 0
        for task in tasks
    )

    if all_completed:
        project.status = "completed"
    else:
        project.status = "active"

    update_project(project, user_id)

    return project.status



