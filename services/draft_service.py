"""Сервис управления черновиками и историей диалогов."""

from database import (
    create_project_draft,
    get_project_draft,
    update_project_draft,
    delete_project_draft,
    get_draft_conversation,
    save_conversation_message,
    get_conversation_messages,
    save_draft_dialog_step,
    confirm_project_draft,
)

from models import Project, ProjectDraft


def create_draft(
    user_id: int,
    collected_data: dict | None = None,
) -> ProjectDraft:
    """Создаёт новый черновик и диалог."""

    return create_project_draft(
        user_id=user_id,
        collected_data=collected_data,
    )


def get_draft(
    user_id: int,
) -> ProjectDraft | None:
    """Возвращает незавершённый черновик пользователя."""

    return get_project_draft(user_id)


def update_draft(
    draft_id: int,
    user_id: int,
    collected_data: dict,
) -> ProjectDraft:
    """Сохраняет обновлённые данные черновика."""

    return update_project_draft(
        draft_id=draft_id,
        user_id=user_id,
        collected_data=collected_data,
    )


def save_message(
    draft_id: int,
    user_id: int,
    role: str,
    content: str,
) -> int:
    """Сохраняет сообщение пользователя или AI."""

    conversation = get_draft_conversation(
        draft_id,
        user_id,
    )

    if conversation is None:
        raise ValueError(
            "Диалог черновика не найден."
        )

    return save_conversation_message(
        conversation_id=conversation.id,
        user_id=user_id,
        role=role,
        content=content,
    )


def get_history(
    draft_id: int,
    user_id: int,
) -> list[dict]:
    """Возвращает историю в формате AI-модуля."""

    conversation = get_draft_conversation(
        draft_id,
        user_id,
    )

    if conversation is None:
        raise ValueError(
            "Диалог черновика не найден."
        )

    messages = get_conversation_messages(
        conversation_id=conversation.id,
        user_id=user_id,
    )

    return [
        {
            "role": message.role,
            "content": message.content,
        }
        for message in messages
    ]


def restore_draft(
    user_id: int,
) -> dict | None:
    """Восстанавливает черновик и историю диалога."""

    draft = get_project_draft(user_id)

    if draft is None:
        return None

    conversation = get_draft_conversation(
        draft.id,
        user_id,
    )

    if conversation is None:
        raise ValueError(
            "Для черновика отсутствует диалог."
        )

    history = get_history(
        draft.id,
        user_id,
    )

    return {
        "draft_id": draft.id,
        "conversation_id": conversation.id,
        "user_id": user_id,
        "project_draft": draft.collected_data,
        "conversation_history": history,
        "status": conversation.status,
    }


def save_dialog_step(
    draft_id: int,
    user_id: int,
    collected_data: dict,
    messages: list[dict],
    status: str,
) -> None:
    """Сохраняет завершённый шаг уточняющего диалога."""

    status_mapping = {
        "need_info": "collecting",
        "collecting": "collecting",
        "ready_for_confirmation": "ready_for_confirmation",
    }

    if status not in status_mapping:
        raise ValueError(
            "Неизвестный статус диалога."
        )

    save_draft_dialog_step(
        draft_id=draft_id,
        user_id=user_id,
        collected_data=collected_data,
        messages=messages,
        status=status_mapping[status],
    )


def confirm_draft(
    draft_id: int,
    user_id: int,
) -> Project:
    """Подтверждает черновик и создаёт полноценный проект."""

    return confirm_project_draft(
        draft_id=draft_id,
        user_id=user_id,
    )


def cancel_draft(
    draft_id: int,
    user_id: int,
) -> bool:
    """Отменяет создание проекта."""

    return delete_project_draft(
        draft_id=draft_id,
        user_id=user_id,
    )