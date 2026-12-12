"""Временный сервис расписания."""

from copy import deepcopy
from datetime import date, timedelta
from uuid import uuid4


async def prepare_demo_project(
    project_draft: dict,
    analysis_result: dict
) -> dict:
    """Подготавливает временный проект и отдельные задачи."""

    project_id = str(uuid4())

    source_tasks = analysis_result["tasks"]

    task_ids = {
        task["key"]: str(uuid4())
        for task in source_tasks
    }

    tasks = []

    for task in source_tasks:
        tasks.append({
            "id": task_ids[task["key"]],
            "project_id": project_id,
            "title": task["title"],
            "description": task["description"],
            "estimated_minutes": task["estimated_minutes"],
            "remaining_estimated_minutes": task["estimated_minutes"],
            "priority": task["priority"],
            "order": task["order"],
            "depends_on": [
                task_ids[key]
                for key in task.get("depends_on", [])
            ],
            "status": "pending",
            "completed_at": None,
        })

    start_date = date.today()
    deadline = start_date + timedelta(days=2)

    return {
        "id": project_id,
        "title": project_draft["title"],
        "start_date": start_date.isoformat(),
        "deadline": deadline.isoformat(),
        "tasks": tasks,
    }


async def create_schedule(
    project: dict,
    daily_limit: int,
    version: int = 1
) -> dict:
    """Возвращает один из демонстрационных вариантов."""

    tasks = sorted(
        project["tasks"],
        key=lambda task: task["order"]
    )

    durations = [
        task["estimated_minutes"]
        for task in tasks
    ]

    if durations != [30, 90, 30]:
        raise ValueError(
            "Неподдерживаемый тестовый набор задач"
        )

    if daily_limit not in (30, 90):
        raise ValueError(
            "Неподдерживаемый тестовый дневной лимит"
        )

    schedule = {
        "project_id": project["id"],
        "version": version,
        "proposed_by": "python",
        "validation_status": "valid",
        "status": "pending_confirmation",
        "days": [],
    }

    if daily_limit == 30:
        schedule["validation_status"] = "over_capacity"
        return schedule

    start_date = date.fromisoformat(
        project["start_date"]
    )

    # Заранее заданный тестовый сценарий.
    for index, task in enumerate(tasks):
        planned_date = start_date + timedelta(
            days=index
        )

        schedule["days"].append({
            "date": planned_date.isoformat(),
            "items": [
                {
                    "task_id": task["id"],
                    "planned_minutes": task["estimated_minutes"],
                }
            ],
        })

    return schedule


async def confirm_schedule(schedule: dict) -> dict:
    """Имитирует подтверждение расписания."""

    if schedule["validation_status"] != "valid":
        raise ValueError(
            "Нельзя подтвердить некорректное расписание"
        )

    if schedule["status"] != "pending_confirmation":
        raise ValueError(
            "Расписание уже обработано"
        )

    updated_schedule = deepcopy(schedule)

    updated_schedule["status"] = "active"

    return updated_schedule