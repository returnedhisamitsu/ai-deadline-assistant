from database import (
    delete_project,
    get_project,
    save_project,
    update_project,
    get_projects_by_user,
    get_project_for_user,
)
from models import Project




def create_project(project: Project) -> Project:
    """Создаёт новый проект и сохраняет его в SQLite."""

    # 1. Сохраняем проект.
    # SQLite самостоятельно назначает ему ID.
    new_project_id = save_project(project)

    # 2. Создаём копию проекта с полученным ID.
    created_project = project.model_copy(
        update={"id": new_project_id}
    )

    # 3. Возвращаем проект с настоящим ID из SQLite.
    return created_project




def update_project_data(
    project: Project,
    user_id: int,
) -> Project:
    """Обновляет проект, если он принадлежит пользователю."""

    if user_id <= 0:
        raise ValueError("ID пользователя должен быть положительным.")

    existing_project = get_project_for_user(
        project.id,
        user_id,
    )

    if existing_project is None:
        raise ValueError(
            "Проект не найден или у пользователя нет к нему доступа."
        )

    # Не позволяем изменить владельца проекта.
    project = project.model_copy(
        update={"user_id": user_id}
    )

    update_project(project, user_id)

    return project







def get_user_projects(user_id: int) -> list[Project]:
    """Возвращает все проекты пользователя."""

    if user_id <= 0:
        raise ValueError("ID пользователя должен быть положительным.")

    projects = get_projects_by_user(user_id)

    return projects






def remove_project(
    project_id: int,
    user_id: int,
) -> None:
    """Удаляет проект, если он принадлежит пользователю."""

    if project_id <= 0:
        raise ValueError("ID проекта должен быть положительным.")

    if user_id <= 0:
        raise ValueError("ID пользователя должен быть положительным.")

    existing_project = get_project_for_user(
        project_id,
        user_id,
    )

    if existing_project is None:
        raise ValueError(
            "Проект не найден или у пользователя нет к нему доступа."
        )

    delete_project(project_id, user_id)


