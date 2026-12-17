from datetime import date

from database import (
    init_database,
    save_project,
    get_project,
    create_conversation,
    get_conversation,
    save_conversation_message,
    get_conversation_messages,
    update_conversation_status,
    delete_project,
)
from models import Project


# --------------------------------------------------------
# 1. ИНИЦИАЛИЗАЦИЯ И СОЗДАНИЕ ТЕСТОВОГО ПРОЕКТА
# --------------------------------------------------------

print("\n1. СОЗДАНИЕ ТЕСТОВОГО ПРОЕКТА")

init_database()

test_user_id = 987654321

test_project = Project(
    id=0,
    user_id=test_user_id,
    title="Тестовый проект для проверки диалогов",
    description="Проект используется только для тестирования этапа 6.",
    domain="Обучение",
    deadline=date(2027, 1, 1),
    daily_available_minutes=120,
    available_weekdays=[1, 2, 3, 4, 5],
    user_context=None,
    status="draft",
)

project_id = save_project(test_project)

print("Тестовый проект создан. ID:", project_id)


try:
    # ----------------------------------------------------
    # 2. СОЗДАНИЕ ДИАЛОГА
    # ----------------------------------------------------

    print("\n2. СОЗДАНИЕ ДИАЛОГА")

    conversation_id = create_conversation(
        project_id=project_id,
        user_id=test_user_id,
    )

    conversation = get_conversation(
        conversation_id=conversation_id,
        user_id=test_user_id,
    )

    print("Диалог создан:", conversation is not None)
    print("Начальный статус:", conversation.status if conversation else None)
    print(
        "Правильный владелец:",
        conversation.user_id == test_user_id if conversation else False,
    )

    # ----------------------------------------------------
    # 3. СОХРАНЕНИЕ СООБЩЕНИЙ
    # ----------------------------------------------------

    print("\n3. СОХРАНЕНИЕ СООБЩЕНИЙ")

    user_message_id = save_conversation_message(
        conversation_id=conversation_id,
        user_id=test_user_id,
        role="user",
        content="Хочу подготовиться к экзамену по математике.",
    )

    assistant_message_id = save_conversation_message(
        conversation_id=conversation_id,
        user_id=test_user_id,
        role="assistant",
        content="Сколько времени ты можешь заниматься каждый день?",
    )

    messages = get_conversation_messages(
        conversation_id=conversation_id,
        user_id=test_user_id,
    )

    print("ID сообщения пользователя:", user_message_id)
    print("ID сообщения AI:", assistant_message_id)
    print("Количество сохранённых сообщений:", len(messages))
    print("Первое сообщение сохранено:", messages[0].role == "user")
    print("Второе сообщение сохранено:", messages[1].role == "assistant")

    # ----------------------------------------------------
    # 4. ПРОВЕРКА СОХРАНЕНИЯ ИСТОРИИ
    # ----------------------------------------------------

    print("\n4. ПРОВЕРКА ВОССТАНОВЛЕНИЯ ИСТОРИИ")

    restored_messages = get_conversation_messages(
        conversation_id=conversation_id,
        user_id=test_user_id,
    )

    print("История восстановлена:", len(restored_messages) == 2)
    print(
        "Текст первого сообщения сохранён:",
        restored_messages[0].content
        == "Хочу подготовиться к экзамену по математике.",
    )
    print(
        "Текст второго сообщения сохранён:",
        restored_messages[1].content
        == "Сколько времени ты можешь заниматься каждый день?",
    )

    # ----------------------------------------------------
    # 5. ПРОВЕРКА ИЗМЕНЕНИЯ СТАТУСА
    # ----------------------------------------------------

    print("\n5. ПРОВЕРКА ИЗМЕНЕНИЯ СТАТУСА")

    status_updated = update_conversation_status(
        conversation_id=conversation_id,
        user_id=test_user_id,
        status="ready_for_confirmation",
    )

    updated_conversation = get_conversation(
        conversation_id=conversation_id,
        user_id=test_user_id,
    )

    print("Статус изменён:", status_updated)
    print(
        "Новый статус правильный:",
        updated_conversation.status == "ready_for_confirmation",
    )

    # ----------------------------------------------------
    # 6. ПРОВЕРКА ЗАЩИТЫ ОТ ЧУЖОГО ПОЛЬЗОВАТЕЛЯ
    # ----------------------------------------------------

    print("\n6. ПРОВЕРКА ЗАЩИТЫ ОТ ЧУЖОГО ПОЛЬЗОВАТЕЛЯ")

    foreign_conversation = get_conversation(
        conversation_id=conversation_id,
        user_id=111111111,
    )

    print(
        "Чужой пользователь не получил диалог:",
        foreign_conversation is None,
    )

    try:
        save_conversation_message(
            conversation_id=conversation_id,
            user_id=111111111,
            role="user",
            content="Попытка отправить чужое сообщение.",
        )

        print("ОШИБКА: чужой пользователь смог добавить сообщение.")

    except ValueError as error:
        print("Чужой пользователь не может добавить сообщение:")
        print(error)

    # ----------------------------------------------------
    # 7. ПРОВЕРКА НЕКОРРЕКТНЫХ ДАННЫХ
    # ----------------------------------------------------

    print("\n7. ПРОВЕРКА НЕКОРРЕКТНЫХ ДАННЫХ")

    try:
        save_conversation_message(
            conversation_id=conversation_id,
            user_id=test_user_id,
            role="system",
            content="Некорректная роль.",
        )

        print("ОШИБКА: некорректная роль принята.")

    except ValueError as error:
        print("Некорректная роль отклонена:")
        print(error)

    try:
        save_conversation_message(
            conversation_id=conversation_id,
            user_id=test_user_id,
            role="user",
            content="   ",
        )

        print("ОШИБКА: пустое сообщение принято.")

    except ValueError as error:
        print("Пустое сообщение отклонено:")
        print(error)

    try:
        update_conversation_status(
            conversation_id=conversation_id,
            user_id=test_user_id,
            status="unknown",
        )

        print("ОШИБКА: некорректный статус принят.")

    except ValueError as error:
        print("Некорректный статус отклонён:")
        print(error)

    # ----------------------------------------------------
    # 8. ПРОВЕРКА СОХРАНЕНИЯ ПРОЕКТА
    # ----------------------------------------------------

    print("\n8. ПРОВЕРКА СОХРАНЕНИЯ ЧЕРНОВИКА ПРОЕКТА")

    saved_project = get_project(project_id)

    print("Проект найден:", saved_project is not None)
    print(
        "Статус проекта — draft:",
        saved_project.status == "draft" if saved_project else False,
    )
    print(
        "Название проекта сохранено:",
        saved_project.title == test_project.title if saved_project else False,
    )

finally:
    # ----------------------------------------------------
    # 9. УДАЛЕНИЕ ТЕСТОВЫХ ДАННЫХ
    # ----------------------------------------------------

    print("\n9. УДАЛЕНИЕ ТЕСТОВЫХ ДАННЫХ")

    delete_project(
        project_id=project_id,
        user_id=test_user_id,
    )

    remaining_project = get_project(project_id)

    print("Тестовый проект удалён:", remaining_project is None)

    remaining_conversation = get_conversation(
        conversation_id=conversation_id,
        user_id=test_user_id,
    )

    print(
        "Связанный диалог удалён:",
        remaining_conversation is None,
    )

    print("\nПРОВЕРКА ЭТАПА 6 ЗАВЕРШЕНА.")
