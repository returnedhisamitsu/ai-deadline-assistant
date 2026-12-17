from graphlib import CycleError, TopologicalSorter

from ai.models import AnalysisTask
from database import save_tasks_atomically
from models import Task


# Преобразование приоритетов AI в числа Backend.
PRIORITY_MAPPING = {
    "low": 1,
    "medium": 2,
    "high": 3,
}


def save_ai_tasks(
    project_id: int,
    ai_tasks: list[AnalysisTask],
    *,
    user_id: int | None = None,
    analysis_json: str | None = None,
) -> list[Task]:
    """Преобразует задачи AI в Backend-модели и сохраняет их."""

    if not ai_tasks:
        raise ValueError("AI не вернул задачи.")
    if any(not task.title.strip() or not task.description.strip() for task in ai_tasks):
        raise ValueError("Пустое название или описание задачи.")
    if len({task.order for task in ai_tasks}) != len(ai_tasks):
        raise ValueError("Порядковые номера задач повторяются.")

    # 1. Проверяем уникальность ключей AI.
    task_keys = [task.key for task in ai_tasks]

    if any(not key.strip() for key in task_keys):
        raise ValueError("AI вернул пустой ключ задачи.")

    if len(task_keys) != len(set(task_keys)):
        raise ValueError("AI вернул повторяющиеся ключи задач.")

    # 2. Создаём соответствие ключей AI и индексов задач.
    task_indexes = {
        task.key: index
        for index, task in enumerate(ai_tasks)
    }

    # 3. Проверяем приоритеты и зависимости до сохранения.
    dependency_indexes = []

    for ai_task in ai_tasks:
        if ai_task.priority not in PRIORITY_MAPPING:
            raise ValueError(
                f"Неизвестный приоритет: {ai_task.priority}"
            )

        if len(ai_task.depends_on) != len(set(ai_task.depends_on)):
            raise ValueError(
                f"Задача {ai_task.key} содержит повторяющиеся зависимости."
            )

        dependencies = []

        for dependency_key in ai_task.depends_on:
            if dependency_key not in task_indexes:
                raise ValueError(
                    f"Задача {ai_task.key} зависит от "
                    f"неизвестной задачи {dependency_key}."
                )

            if dependency_key == ai_task.key:
                raise ValueError(
                    f"Задача {ai_task.key} зависит сама от себя."
                )

            dependencies.append(task_indexes[dependency_key])

        dependency_indexes.append(dependencies)

    try:
        TopologicalSorter(dict(enumerate(dependency_indexes))).prepare()
    except CycleError as exc:
        raise ValueError("Циклические зависимости задач.") from exc

    # 4. Преобразуем задачи AI в Backend-модели.
    backend_tasks = []

    for ai_task in ai_tasks:
        task = Task(
            id=0,
            project_id=project_id,
            title=ai_task.title,
            description=ai_task.description,
            estimated_minutes=ai_task.estimated_minutes,
            remaining_estimated_minutes=ai_task.estimated_minutes,
            priority=PRIORITY_MAPPING[ai_task.priority],
            order=ai_task.order,
            depends_on=[],
            status="pending",
        )

        backend_tasks.append(task)

    # 5. Сохраняем весь набор задач одной транзакцией.
    return save_tasks_atomically(
        backend_tasks,
        dependency_indexes,
        user_id=user_id,
        analysis_json=analysis_json,
    )
