"""Единый интерфейс чтения проектов для Telegram и Mini App."""

from database import get_project_for_user, get_tasks_by_project, get_active_schedule
from models import Project
from services.project_service import get_user_projects
from services.progress import calculate_project_progress


def _build_view(project: Project) -> dict:
    tasks = get_tasks_by_project(project.id)
    schedule = get_active_schedule(project.id)
    total = sum(task.estimated_minutes for task in tasks)
    completed = sum(task.estimated_minutes - task.remaining_estimated_minutes for task in tasks)
    percent = calculate_project_progress(tasks)

    schedule_view = None
    if schedule is not None:
        days = {}
        for item in sorted(schedule.items, key=lambda item: item.scheduled_date):
            days.setdefault(item.scheduled_date.isoformat(), []).append({
                "task_id": item.task_id,
                "planned_minutes": item.planned_minutes,
            })
        schedule_view = {
            "id": schedule.id,
            "project_id": schedule.project_id,
            "status": schedule.status,
            "days": [{"date": day, "items": items} for day, items in days.items()],
        }

    return {
        "project": project.model_dump(mode="json", exclude={"user_id", "user_context"}),
        "tasks": [task.model_dump(mode="json") for task in tasks],
        "schedule": schedule_view,
        "progress": {
            "project_id": project.id,
            "total_tasks": len(tasks),
            "completed_tasks": sum(task.status == "completed" for task in tasks),
            "total_weight_minutes": total,
            "completed_weight_minutes": completed,
            "progress_percent": percent,
        },
    }


def get_project_view(user_id: int, project_id: int) -> dict | None:
    """Возвращает проект только его владельцу."""
    if user_id <= 0 or project_id <= 0:
        raise ValueError("ID должны быть положительными.")
    project = get_project_for_user(project_id, user_id)
    return _build_view(project) if project is not None else None


def get_user_project_views(user_id: int) -> list[dict]:
    """Возвращает проекты пользователя вместе со связанными данными."""
    return [_build_view(project) for project in get_user_projects(user_id)]
