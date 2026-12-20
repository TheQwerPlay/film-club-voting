"""Pydantic-схемы: валидация входных данных (R12) и формат ответов API."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from app.models import MeetingStatus

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


def to_naive_utc(value: datetime) -> datetime:
    """Приводим всё к UTC без tzinfo: SQLite не хранит таймзону (см. шаг 0)."""
    if value.tzinfo is not None:
        return value.astimezone(UTC).replace(tzinfo=None)
    return value  # наивное время считаем уже UTC


def squeeze_spaces(value: str) -> str:
    """'  Бегущий   по лезвию ' -> 'Бегущий по лезвию' (важно для дедупликации R7)."""
    cleaned = " ".join(value.split())
    if not cleaned:
        raise ValueError("значение не может быть пустым")
    return cleaned


UtcDateTime = Annotated[datetime, AfterValidator(to_naive_utc)]
CleanStr = Annotated[str, AfterValidator(squeeze_spaces)]


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- участники ----------
class MemberCreate(BaseModel):
    name: CleanStr = Field(min_length=2, max_length=80, examples=["Аня"])
    email: str = Field(max_length=255, pattern=EMAIL_PATTERN, examples=["anya@club.ru"])


class MemberOut(ORMModel):
    id: int
    name: str
    email: str
    is_active: bool
    created_at: datetime


# ---------- встречи ----------
class MeetingCreate(BaseModel):
    title: CleanStr = Field(min_length=3, max_length=120, examples=["Субботний показ"])
    scheduled_at: UtcDateTime = Field(examples=["2026-12-19T18:00:00Z"])
    voting_deadline: UtcDateTime = Field(examples=["2026-12-18T20:00:00Z"])

    @model_validator(mode="after")
    def deadline_before_screening(self) -> MeetingCreate:
        if self.voting_deadline >= self.scheduled_at:
            raise ValueError("voting_deadline должен быть строго раньше scheduled_at")
        return self


class MeetingOut(ORMModel):
    id: int
    title: str
    status: MeetingStatus
    scheduled_at: datetime
    voting_deadline: datetime
    winner_nomination_id: int | None
    created_at: datetime


# ---------- номинации ----------
class NominationCreate(BaseModel):
    title: CleanStr = Field(min_length=1, max_length=200, examples=["Прибытие"])
    year: int = Field(ge=1888, examples=[2016])
    director: CleanStr | None = Field(default=None, max_length=120)
    duration_min: int = Field(default=100, gt=0, le=1000)
    description: str | None = Field(default=None, max_length=2000)
    proposed_by: int = Field(gt=0, description="id участника, предложившего фильм")

    @model_validator(mode="after")
    def year_not_too_far(self) -> NominationCreate:
        limit = datetime.now(UTC).year + 5
        if self.year > limit:
            raise ValueError(f"year не может быть больше {limit}")
        return self


class NominationOut(ORMModel):
    id: int
    meeting_id: int
    title: str
    year: int
    director: str | None
    duration_min: int
    description: str | None
    proposed_by: int
    created_at: datetime
    votes_count: int = 0


# ---------- голоса ----------
class VoteCreate(BaseModel):
    member_id: int = Field(gt=0, examples=[1])


class VoteOut(BaseModel):
    id: int
    nomination_id: int
    member_id: int
    created_at: datetime
    votes_used: int = Field(description="сколько голосов участник уже отдал на этой встрече")
    votes_limit: int


# ---------- итоги ----------
class StandingOut(BaseModel):
    nomination_id: int
    title: str
    year: int
    votes: int
    position: int = Field(description="место с учётом тай-брейка по времени номинации")


class MeetingResultsOut(BaseModel):
    meeting_id: int
    status: MeetingStatus
    voting_deadline: datetime
    total_votes: int
    voters: int = Field(description="число разных проголосовавших участников")
    quorum_required: int
    quorum_reached: bool
    winner: StandingOut | None = Field(description="заполняется только у закрытой встречи")
    standings: list[StandingOut]


# ---------- ошибки ----------
class ErrorDetail(BaseModel):
    code: str
    message: str
    details: list[dict[str, Any]] | None = None


class ErrorResponse(BaseModel):
    error: ErrorDetail


NOT_FOUND_RESPONSE = {404: {"model": ErrorResponse, "description": "Ресурс не найден"}}
CONFLICT_RESPONSE = {409: {"model": ErrorResponse, "description": "Нарушено бизнес-правило"}}
FORBIDDEN_RESPONSE = {403: {"model": ErrorResponse, "description": "Действие запрещено участнику"}}
