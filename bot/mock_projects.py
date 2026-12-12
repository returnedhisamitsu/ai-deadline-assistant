"""Демонстрационные данные для раздела «Мои проекты»."""

from datetime import date, timedelta


async def get_projects(telegram_user_id: int) -> list[dict]:
    """Возвращает демонстрационный список проектов."""

    return [
        {
            "id": "demo_project_001",
            "user_id": f"demo_{telegram_user_id}",
            "title": "Подготовка к экзамену",
            "deadline": (date.today() + timedelta(days=2)).isoformat(),
            "daily_available_minutes": 90,
            "status": "active",
        }
    ]


async def get_project_details(
    telegram_user_id: int,
    project_id: str
) -> tuple | None:
    """Возвращает демонстрационный проект, задачи и расписание."""

    projects = await get_projects(telegram_user_id)

    project = next(
        (item for item in projects if item["id"] == project_id),
        None
    )

    if project is None:
        return None

    tasks = [
        {
            "id": "demo_task_001",
            "project_id": project_id,
            "title": "Подготовить материалы",
            "estimated_minutes": 30,
            "status": "pending",
        },
        {
            "id": "demo_task_002",
            "project_id": project_id,
            "title": "Выполнить основную часть",
            "estimated_minutes": 90,
            "status": "pending",
        },
        {
            "id": "demo_task_003",
            "project_id": project_id,
            "title": "Проверить результат",
            "estimated_minutes": 30,
            "status": "pending",
        },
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

    return project, tasks, schedule