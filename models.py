from datetime import date, datetime, timezone
from typing import Literal

from pydantic import (
    BaseModel,
    Field,
    JsonValue,
    field_validator,
    model_validator,
)


MINUTES_PER_DAY = 24 * 60


class Project(BaseModel):
    id: int
    user_id: int

    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1)

    domain: str | None = None
    deadline: date

    daily_available_minutes: int = Field(gt=0, le=MINUTES_PER_DAY)
    available_weekdays: list[int] = Field(
        min_length=1,
        max_length=7,
    )

    user_context: str | None = None

    status: Literal[
        "draft",
        "active",
        "completed",
    ] = "draft"

    @field_validator("available_weekdays")
    @classmethod
    def validate_available_weekdays(
        cls,
        weekdays: list[int],
    ) -> list[int]:
        for day in weekdays:
            if day < 1 or day > 7:
                raise ValueError(
                    "День недели должен быть числом от 1 до 7"
                )

        if len(weekdays) != len(set(weekdays)):
            raise ValueError(
                "Дни недели не должны повторяться"
            )

        return weekdays


class ProjectDraft(BaseModel):
    """Неполный черновик проекта."""

    id: int
    user_id: int

    collected_data: dict[str, JsonValue] = Field(
        default_factory=dict
    )

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


class Task(BaseModel):
    id: int
    project_id: int

    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1)

    estimated_minutes: int = Field(gt=0)
    remaining_estimated_minutes: int = Field(ge=0)

    priority: int = Field(ge=1, le=3)
    order: int = Field(ge=1)

    depends_on: list[int] = Field(default_factory=list)

    status: Literal["pending", "completed"] = "pending"
    completed_at: date | None = None

    @field_validator("depends_on")
    @classmethod
    def validate_dependencies(
        cls,
        dependencies: list[int],
    ) -> list[int]:
        if any(dependency <= 0 for dependency in dependencies):
            raise ValueError(
                "ID зависимых задач должны быть положительными"
            )

        if len(dependencies) != len(set(dependencies)):
            raise ValueError(
                "Зависимости не должны повторяться"
            )

        return dependencies


class ScheduleItem(BaseModel):
    task_id: int
    scheduled_date: date

    planned_minutes: int = Field(gt=0)


class Schedule(BaseModel):
    id: int
    project_id: int

    status: Literal[
        "pending",
        "active",
        "archived",
        "rejected",
    ] = "pending"

    daily_limit: int | None = Field(default=None, ge=1, le=MINUTES_PER_DAY)
    items: list[ScheduleItem] = Field(default_factory=list)


class Conversation(BaseModel):
    """Диалог пользователя по сбору информации о проекте."""

    id: int
    user_id: int

    project_id: int | None = None
    draft_id: int | None = None

    status: Literal[
        "collecting",
        "ready_for_confirmation",
        "confirmed",
        "cancelled",
    ] = "collecting"

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    @model_validator(mode="after")
    def validate_conversation_target(self):
        """Проверяет связь диалога с проектом или черновиком."""

        if (self.project_id is None) == (self.draft_id is None):
            raise ValueError(
                "Диалог должен быть связан либо с проектом, "
                "либо с черновиком."
            )

        return self


class ConversationMessage(BaseModel):
    """Отдельное сообщение внутри диалога."""

    id: int
    conversation_id: int

    role: Literal["user", "assistant"]
    content: str = Field(min_length=1)

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )