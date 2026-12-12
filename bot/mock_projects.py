"""Демонстрационные данные для раздела «Мои проекты»."""

from datetime import date, timedelta


DEMO_PROJECT_ID = "demo_project_001"

DEMO_TASKS = [
    ("demo_task_001", "Подготовить материалы", 30),
    ("demo_task_002", "Выполнить основную часть", 90),
    ("demo_task_003", "Проверить результат", 30),
]

_completed_tasks: dict[int, set[str]] = {}

async def get_projects(telegram_user_id: int) -> list[dict]:
    """Возвращает демонстрационный список проектов."""

    completed = _completed_tasks.get(telegram_user_id, set())

    status = (
        "completed"
        if len(completed) == len(DEMO_TASKS)
        else "active"
    )

    return [
        {
            "id": DEMO_PROJECT_ID,
            "user_id": f"demo_{telegram_user_id}",
            "title": "Подготовка к экзамену",
            "deadline": (date.today() + timedelta(days=2)).isoformat(),
            "daily_available_minutes": 90,
            "status": status,
        }
    ]


def calculate_progress(project_id: str, tasks: list[dict]) -> dict:
    """Рассчитывает демонстрационный взвешенный прогресс."""

    completed = [
        task for task in tasks
        if task["status"] == "completed"
    ]

    total_minutes = sum(
        task["estimated_minutes"] for task in tasks
    )

    completed_minutes = sum(
        task["estimated_minutes"] for task in completed
    )

    percent = (
        completed_minutes / total_minutes * 100
        if total_minutes else 0
    )

    return {
        "project_id": project_id,
        "completed_tasks": len(completed),
        "total_tasks": len(tasks),
        "completed_weight_minutes": completed_minutes,
        "total_weight_minutes": total_minutes,
        "progress_percent": round(percent, 1),
    }


async def get_project_details(
    telegram_user_id: int,
    project_id: str
) -> tuple | None:
    """Возвращает проект, задачи, расписание и прогресс."""

    projects = await get_projects(telegram_user_id)

    project = next(
        (item for item in projects if item["id"] == project_id),
        None
    )

    if project is None:
        return None

    completed = _completed_tasks.get(telegram_user_id, set())

    tasks = [
        {
            "id": task_id,
            "project_id": project_id,
            "title": title,
            "estimated_minutes": minutes,
            "status": (
                "completed" if task_id in completed else "pending"
            ),
        }
        for task_id, title, minutes in DEMO_TASKS
    ]

    schedule = {
        "project_id": project_id,
        "version": 1,
        "proposed_by": "python",
        "validation_status": "valid",
        "status": "active",
        "days": [
            {
                "date": (date.today() + timedelta(days=index)).isoformat(),
                "items": [
                    {
                        "task_id": task["id"],
                        "planned_minutes": task["estimated_minutes"],
                    }
                ],
            }
            for index, task in enumerate(tasks)
        ],
    }

    progress = calculate_progress(project_id, tasks)

    return project, tasks, schedule, progress


async def complete_task(
    telegram_user_id: int,
    task_id: str
) -> str | None:
    """Отмечает демонстрационную задачу выполненной."""

    valid_ids = {task[0] for task in DEMO_TASKS}

    if task_id not in valid_ids:
        return None

    completed = _completed_tasks.setdefault(
        telegram_user_id,
        set()
    )

    if task_id in completed:
        return None

    completed.add(task_id)

    return DEMO_PROJECT_ID