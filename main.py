from datetime import date

from database import get_project, init_database, update_project


init_database()

project = get_project(1)

if project is None:
    print("Проект не найден")
else:
    print("До обновления:")
    print("Название:", project.title)
    print("Доступное время:", project.daily_available_minutes)

    project.title = "Обновлённый Telegram-бот"
    project.daily_available_minutes = 240

    update_project(project)

    updated_project = get_project(1)

    print("\nПосле обновления:")
    print("Название:", updated_project.title)
    print("Доступное время:", updated_project.daily_available_minutes)