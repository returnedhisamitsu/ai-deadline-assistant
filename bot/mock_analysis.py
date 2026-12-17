"""Временный сервис анализа для проверки Telegram-интерфейса."""


async def analyze_project(project_draft: dict) -> dict:
    """Возвращает демонстрационный результат в формате Analysis Result."""

    return {
        "status": "analysis_ready",
        "summary": (
            f"Демонстрационное разбиение проекта «{project_draft['title']}»."
        ),
        "difficulty": "medium",
        "tasks": [
            {
                "key": "task_001",
                "title": "Подготовить материалы",
                "description": "Уточнить требования и собрать нужные материалы.",
                "estimated_minutes": 30,
                "priority": "high",
                "order": 1,
                "depends_on": [],
            },
            {
                "key": "task_002",
                "title": "Выполнить основную часть",
                "description": "Выполнить основные требования задания.",
                "estimated_minutes": 90,
                "priority": "high",
                "order": 2,
                "depends_on": ["task_001"],
            },
            {
                "key": "task_003",
                "title": "Проверить результат",
                "description": "Проверить выполненную работу и исправить ошибки.",
                "estimated_minutes": 30,
                "priority": "medium",
                "order": 3,
                "depends_on": ["task_002"],
            },
        ],
    }