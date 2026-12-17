
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field


class AIResponseBase(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True
    )


class ConversationUserContext(AIResponseBase):
    experience_level: str | None
    skills: list[str] | None
    notes: str | None


class CollectedProjectData(AIResponseBase):
    title: str | None
    description: str | None

    domain: Literal[
        "education",
        "programming",
        "work",
        "personal",
        "other"
    ] | None

    deadline: str | None

    daily_available_minutes: Annotated[
        int, Field(ge=1)
    ] | None

    available_weekdays: list[
        Annotated[int, Field(ge=1, le=7)]
    ] | None

    user_context: ConversationUserContext


class ConversationResponse(AIResponseBase):
    status: Literal[
        "need_info",
        "ready_for_confirmation"
    ]

    message: str

    field: Literal[
        "title",
        "description",
        "domain",
        "deadline",
        "daily_available_minutes",
        "available_weekdays",
        "experience_level",
        "skills",
        "notes"
    ] | None

    collected_data: CollectedProjectData


class AnalysisTask(AIResponseBase):
    key: str
    title: str
    description: str
    estimated_minutes: Annotated[int, Field(ge=1)]

    priority: Literal[
        "low",
        "medium",
        "high"
    ]

    order: int
    depends_on: list[str]


class AnalysisResponse(AIResponseBase):
    status: Literal["analysis_ready"]

    summary: str

    difficulty: Literal[
        "easy",
        "medium",
        "hard"
    ]

    tasks: list[AnalysisTask]