
from collections import defaultdict
from datetime import date
from models import MINUTES_PER_DAY, Project, Schedule, Task


def validate_schedule(
    project: Project,
    tasks: list[Task],
    schedule: Schedule,
    occupied: dict[date, int] | None = None,
) -> list[str]:
    errors: list[str] = []
    occupied = occupied or {}

    # 1. Проверяем, что расписание относится к нужному проекту.
    if schedule.project_id != project.id:
        errors.append("Расписание относится к другому проекту.")

    # Создаём словарь задач для быстрого поиска по ID.
    tasks_by_id = {task.id: task for task in tasks}

    # Здесь будем суммировать минуты по каждому дню.
    daily_minutes: dict = defaultdict(int)

    # Здесь будем суммировать минуты по каждой задаче.
    task_minutes: dict = defaultdict(int)

    # Собираем даты выполнения каждой задачи
    items_by_task: dict[int, list[date]] = defaultdict(list)

    for item in schedule.items:
        task = tasks_by_id.get(item.task_id)

        # 2. Проверяем существование задачи.
        if task is None:
            errors.append(f"Задача с ID {item.task_id} не найдена.")
            continue

        # Проверяем принадлежность задачи проекту.
        if task.project_id != project.id:
            errors.append(f"Задача {task.id} относится к другому проекту.")

        # 3. Проверяем, что задача ещё не выполнена.
        if task.status == "completed":
            errors.append(f"Нельзя планировать выполненную задачу {task.id}.")

        # 4. Проверяем доступность дня недели.
        weekday = item.scheduled_date.isoweekday()

        if weekday not in project.available_weekdays:
            errors.append(
                f"Дата {item.scheduled_date} "
                "не является рабочим днём пользователя."
            )

        # Проверяем дедлайн проекта.
        if item.scheduled_date > project.deadline:
            errors.append(
                f"Дата {item.scheduled_date} "
                "позже дедлайна проекта."
            )

        # Собираем минуты по дням.
        daily_minutes[item.scheduled_date] += item.planned_minutes

        # Собираем минуты по задачам.
        task_minutes[item.task_id] += item.planned_minutes

        # Создали словарь, который хранит даты каждой задачи.
        items_by_task[item.task_id].append(item.scheduled_date)

    # 5. Проверяем дневной лимит.
    for scheduled_date, minutes in daily_minutes.items():
        other = occupied.get(scheduled_date, 0)
        if minutes + other > MINUTES_PER_DAY:
            errors.append(
                f"{scheduled_date}: всего {minutes + other} мин из {MINUTES_PER_DAY}. "
                f"Другие проекты занимают {other} мин. Пересоздай расписание."
            )
        if minutes > project.daily_available_minutes:
            errors.append(
                f"{scheduled_date}: запланировано {minutes} минут, "
                f"доступно только {project.daily_available_minutes}."
            )

    # 6. Проверяем, что не запланировано больше оставшегося времени.
    for task_id, minutes in task_minutes.items():
        task = tasks_by_id.get(task_id)

        if task is not None and minutes > task.remaining_estimated_minutes:
            errors.append(
                f"Задача {task_id}: запланировано {minutes} минут, "
                f"осталось выполнить только "
                f"{task.remaining_estimated_minutes} минут."
            )


    # 7. Проверяем, что все незавершённые задачи включены в расписание.
    unfinished_tasks = [
        task
        for task in tasks
        if task.project_id == project.id
        and task.status != "completed"
        and task.remaining_estimated_minutes > 0
    ]

    # Пустое расписание допустимо только тогда,
    # когда все задачи проекта уже выполнены.
    if not schedule.items and unfinished_tasks:
        errors.append(
            "Расписание пустое: в проекте есть невыполненные задачи."
        )

    # Проверяем полноту распределения времени по каждой задаче.
    for task in unfinished_tasks:
        planned = task_minutes.get(task.id, 0)

        if planned < task.remaining_estimated_minutes:
            errors.append(
                f"Задача {task.id}: запланировано только {planned} "
                f"из {task.remaining_estimated_minutes} оставшихся минут."
            )



    # Проверяем зависимости между задачами.
    for task in tasks:

        # Если задача не запланирована, проверять её начало не нужно.
        if task.id not in items_by_task:
            continue

        # Проверяем каждую зависимость задачи.
        for dependency_id in task.depends_on:

            dependency = tasks_by_id.get(dependency_id)

            if dependency is None:
                errors.append(
                    f"Зависимость {dependency_id} "
                    f"задачи {task.id} не найдена."
                )
                continue

            # Определяем дату завершения зависимой задачи.
            if dependency.status == "completed":
                dependency_end = dependency.completed_at

                if dependency_end is None:
                    errors.append(
                        f"У выполненной задачи {dependency_id} "
                        "не указана дата завершения."
                    )
                    continue

            else:
                dependency_dates = items_by_task.get(dependency_id)

                if not dependency_dates:
                    errors.append(
                        f"Задача {task.id} зависит от задачи "
                        f"{dependency_id}, которая не запланирована."
                    )
                    continue

                dependency_end = max(dependency_dates)

            # Определяем дату начала текущей задачи.
            task_start = min(items_by_task[task.id])

            # Зависимая задача должна завершиться раньше.
            if task_start <= dependency_end:
                errors.append(
                    f"Нарушена зависимость: задача {task.id} "
                    f"начинается {task_start}, "
                    f"но задача {dependency_id} "
                    f"завершается {dependency_end}."
                )


    return errors
