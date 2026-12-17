from datetime import date, timedelta

from models import MINUTES_PER_DAY, Project, Schedule, ScheduleItem, Task


class CapacityError(ValueError):
    """Оставшаяся работа не помещается до дедлайна."""


def next_working_day(
    current_date: date,
    available_weekdays: list[int],
) -> date:
    while current_date.isoweekday() not in available_weekdays:
        current_date += timedelta(days=1)

    return current_date


def create_schedule(
    project: Project,
    tasks: list[Task],
    start_date: date | None = None,
    schedule_id: int = 1,
    occupied: dict[date, int] | None = None,
) -> Schedule:

    occupied = occupied or {}
    if start_date is None:
        start_date = date.today()

    if start_date > project.deadline:
        raise CapacityError("Дата начала позже дедлайна проекта.")

    tasks_by_id = {task.id: task for task in tasks}

    if len(tasks_by_id) != len(tasks):
        raise ValueError("В списке обнаружены повторяющиеся ID задач.")

    for task in tasks:
        if task.project_id != project.id:
            raise ValueError(f"Задача {task.id} относится к другому проекту.")

        # Зависимости завершённых задач больше не проверяем.
        if task.status == "completed" or task.remaining_estimated_minutes == 0:
            continue

        for dependency_id in task.depends_on:
            if dependency_id not in tasks_by_id:
                raise ValueError(f"Зависимая задача {dependency_id} не найдена.")

    schedule_items: list[ScheduleItem] = []

    daily_minutes: dict[date, int] = {}

    completion_dates: dict[int, date] = {}

    completed_ids = {
        task.id
        for task in tasks
        if task.status == "completed"
        or task.remaining_estimated_minutes == 0
    }

    for task in tasks:
        if task.status == "completed":
            if task.completed_at is not None:
                completion_dates[task.id] = task.completed_at
            else:
                # Если дата выполнения неизвестна,
                # считаем задачу завершённой до начала нового расписания.
                completion_dates[task.id] = start_date - timedelta(days=1)

    pending_tasks = {
        task.id: task
        for task in tasks
        if task.id not in completed_ids
    }

    if not pending_tasks or project.status == "completed":
        raise ValueError("Нет незавершённых задач для планирования.")

    while pending_tasks:

        ready_tasks = [
            task
            for task in pending_tasks.values()
            if all(
                dependency_id in completed_ids
                or dependency_id in completion_dates
                for dependency_id in task.depends_on
            )
        ]

        if not ready_tasks:
            raise ValueError(
                "Невозможно составить расписание: "
                "обнаружен цикл или неразрешимая зависимость задач."
            )

        ready_tasks.sort(key=lambda task: task.order)

        for task in ready_tasks:

            dependency_dates = [
                completion_dates[dependency_id]
                for dependency_id in task.depends_on
                if dependency_id in completion_dates
            ]

            task_start_date = start_date

            if dependency_dates:
                latest_dependency_date = max(dependency_dates)

                task_start_date = max(
                    task_start_date,
                    latest_dependency_date + timedelta(days=1),
                )

            current_date = next_working_day(
                task_start_date,
                project.available_weekdays,
            )

            remaining_minutes = task.remaining_estimated_minutes

            while remaining_minutes > 0:

                if current_date > project.deadline:
                    raise CapacityError(
                        f"Не удалось разместить задачу {task.id} "
                        "до дедлайна проекта."
                    )

                used_minutes = daily_minutes.get(current_date, 0)

                day_budget = min(
                    project.daily_available_minutes,
                    MINUTES_PER_DAY - occupied.get(current_date, 0),
                )
                free_minutes = day_budget - used_minutes

                if free_minutes <= 0:
                    current_date = next_working_day(
                        current_date + timedelta(days=1),
                        project.available_weekdays,
                    )
                    continue

                planned_minutes = min(
                    remaining_minutes,
                    free_minutes,
                )

                schedule_items.append(
                    ScheduleItem(
                        task_id=task.id,
                        scheduled_date=current_date,
                        planned_minutes=planned_minutes,
                    )
                )

                daily_minutes[current_date] = used_minutes + planned_minutes

                remaining_minutes -= planned_minutes

                if remaining_minutes > 0:
                    current_date = next_working_day(
                        current_date + timedelta(days=1),
                        project.available_weekdays,
                    )

            completion_dates[task.id] = current_date
            pending_tasks.pop(task.id)

    return Schedule(
        id=schedule_id,
        project_id=project.id,
        items=schedule_items,
    )



def reschedule_schedule(
    project: Project,
    tasks: list[Task],
    start_date: date | None = None,
    schedule_id: int = 1,
    occupied: dict[date, int] | None = None,
) -> Schedule:
    """
    Создаёт новое расписание на основании оставшейся работы.

    Выполненные задачи не планируются повторно.
    Незавершённые задачи распределяются заново.
    """
    return create_schedule(
        project=project,
        tasks=tasks,
        start_date=start_date,
        schedule_id=schedule_id,
        occupied=occupied,
    )

