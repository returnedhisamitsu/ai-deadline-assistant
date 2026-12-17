"""Демонстрационный сервис проектов, задач и расписания."""

from collections import Counter
from copy import deepcopy
from datetime import date, timedelta


DEMO_PROJECT_ID = "demo_project_001"

DEMO_TASKS = [
    ("demo_task_001", "Подготовить материалы", 30),
    ("demo_task_002", "Выполнить основную часть", 90),
    ("demo_task_003", "Проверить результат", 30),
]

WEEKDAY_OPTIONS = {
    "all": [1, 2, 3, 4, 5, 6, 7],
    "weekdays": [1, 2, 3, 4, 5],
    "weekend": [6, 7],
}

_sessions: dict[int, dict] = {}


def get_session(telegram_user_id: int) -> dict:
    """Создаёт демонстрационные данные при первом обращении."""

    if telegram_user_id not in _sessions:
        today = date.today()

        _sessions[telegram_user_id] = {
            "project": {
                "id": DEMO_PROJECT_ID,
                "user_id": f"demo_{telegram_user_id}",
                "title": "Подготовка к экзамену",
                "deadline": (today + timedelta(days=2)).isoformat(),
                "daily_available_minutes": 90,
                "available_weekdays": WEEKDAY_OPTIONS["all"].copy(),
                "status": "active",
            },
            "completed": set(),
            "start_date": today,
            "next_version": 2,
            "proposal": None,
            "schedule": {
                "project_id": DEMO_PROJECT_ID,
                "version": 1,
                "proposed_by": "python",
                "validation_status": "valid",
                "status": "active",
                "days": [
                    {
                        "date": (
                            today + timedelta(days=index)
                        ).isoformat(),
                        "items": [
                            {
                                "task_id": task_id,
                                "planned_minutes": minutes,
                            }
                        ],
                    }
                    for index, (task_id, _, minutes)
                    in enumerate(DEMO_TASKS)
                ],
            },
        }

    return _sessions[telegram_user_id]


def get_tasks(session: dict) -> list[dict]:
    """Возвращает задачи с актуальными статусами."""

    return [
        {
            "id": task_id,
            "project_id": DEMO_PROJECT_ID,
            "title": title,
            "estimated_minutes": minutes,
            "remaining_estimated_minutes": (
                0 if task_id in session["completed"] else minutes
            ),
            "status": (
                "completed"
                if task_id in session["completed"]
                else "pending"
            ),
        }
        for task_id, title, minutes in DEMO_TASKS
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


async def get_projects(telegram_user_id: int) -> list[dict]:
    """Возвращает список демонстрационных проектов."""

    session = get_session(telegram_user_id)

    return [deepcopy(session["project"])]


async def get_project_details(
    telegram_user_id: int,
    project_id: str
) -> tuple | None:
    """Возвращает проект, задачи, расписание и прогресс."""

    if project_id != DEMO_PROJECT_ID:
        return None

    session = get_session(telegram_user_id)

    tasks = get_tasks(session)
    progress = calculate_progress(project_id, tasks)

    return (
        deepcopy(session["project"]),
        tasks,
        deepcopy(session["schedule"]),
        progress,
    )


async def complete_task(
    telegram_user_id: int,
    task_id: str
) -> str | None:
    """Отмечает демонстрационную задачу выполненной."""

    valid_ids = {task[0] for task in DEMO_TASKS}
    session = get_session(telegram_user_id)

    if task_id not in valid_ids:
        return None

    if task_id in session["completed"]:
        return None

    session["completed"].add(task_id)

    session["proposal"] = None

    if len(session["completed"]) == len(DEMO_TASKS):
        session["project"]["status"] = "completed"

    return DEMO_PROJECT_ID


def build_demo_schedule(
    project: dict,
    tasks: list[dict],
    start_date: date,
    version: int
) -> dict:
    """Формирует тестовое расписание из блоков по 30 минут."""

    blocks = [
        task["id"]
        for task in tasks
        if task["status"] == "pending"
        for _ in range(task["remaining_estimated_minutes"] // 30)
    ]

    daily_blocks = project["daily_available_minutes"] // 30
    deadline = date.fromisoformat(project["deadline"])

    days = []
    current_date = start_date

    while blocks and current_date <= deadline:

        if current_date.isoweekday() in project["available_weekdays"]:

            planned = blocks[:daily_blocks]
            blocks = blocks[daily_blocks:]

            days.append({
                "date": current_date.isoformat(),
                "items": [
                    {
                        "task_id": task_id,
                        "planned_minutes": count * 30,
                    }
                    for task_id, count in Counter(planned).items()
                ],
            })

        current_date += timedelta(days=1)

    valid = not blocks

    return {
        "project_id": project["id"],
        "version": version,
        "proposed_by": "python",
        "validation_status": (
            "valid" if valid else "over_capacity"
        ),
        "status": "pending_confirmation",
        "days": days if valid else [],
    }


async def propose_replan(
    telegram_user_id: int,
    project_id: str,
    action: str,
    value: str
) -> tuple | None:
    """Создаёт предложение нового расписания."""

    if project_id != DEMO_PROJECT_ID:
        return None

    session = get_session(telegram_user_id)

    if session["project"]["status"] != "active":
        return None

    project = deepcopy(session["project"])
    tasks = get_tasks(session)

    start_date = max(
        date.today(),
        session["start_date"]
    )

    if action == "time" and value in {"30", "60", "90", "120"}:
        project["daily_available_minutes"] = int(value)

    elif action == "days" and value in WEEKDAY_OPTIONS:
        project["available_weekdays"] = WEEKDAY_OPTIONS[value].copy()

    elif action == "deadline" and value in {"-1", "1", "3"}:
        deadline = date.fromisoformat(project["deadline"])

        project["deadline"] = (
            deadline + timedelta(days=int(value))
        ).isoformat()

    elif action == "skip" and value == "today":
        start_date = max(
            start_date,
            date.today() + timedelta(days=1)
        )

    else:
        return None

    schedule = build_demo_schedule(
        project,
        tasks,
        start_date,
        session["next_version"]
    )

    session["next_version"] += 1

    session["proposal"] = {
        "project": project,
        "schedule": schedule,
        "start_date": start_date,
    }

    progress = calculate_progress(project_id, tasks)

    return project, tasks, schedule, progress


async def confirm_replan(
    telegram_user_id: int,
    project_id: str,
    version: int
) -> bool:
    """Подтверждает актуальное предложение расписания."""

    if project_id != DEMO_PROJECT_ID:
        return False

    session = get_session(telegram_user_id)
    proposal = session["proposal"]

    if proposal is None:
        return False

    schedule = proposal["schedule"]

    if (
        schedule["version"] != version
        or schedule["validation_status"] != "valid"
        or schedule["status"] != "pending_confirmation"
    ):
        return False

    schedule["status"] = "active"

    session["project"] = proposal["project"]
    session["schedule"] = schedule
    session["start_date"] = proposal["start_date"]
    session["proposal"] = None

    return True


async def discard_replan(
    telegram_user_id: int,
    project_id: str
) -> None:
    """Отменяет предложение без изменения активного плана."""

    if project_id == DEMO_PROJECT_ID:
        session = get_session(telegram_user_id)
        session["proposal"] = None