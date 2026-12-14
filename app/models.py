import enum
from datetime import UTC, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    """Единая точка получения времени: UTC без tzinfo (SQLite не хранит таймзону)."""
    return datetime.now(UTC).replace(tzinfo=None)


"""class MeetingStatus(str, enum.Enum)"""


class MeetingStatus(enum.StrEnum):
    draft = "draft"
    open = "open"
    closed = "closed"
    cancelled = "cancelled"


class Member(Base):
    __tablename__ = "members"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    votes: Mapped[list[Vote]] = relationship(back_populates="member")


class Meeting(Base):
    __tablename__ = "meetings"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(120))
    scheduled_at: Mapped[datetime] = mapped_column(DateTime)
    voting_deadline: Mapped[datetime] = mapped_column(DateTime)
    status: Mapped[MeetingStatus] = mapped_column(
        SAEnum(MeetingStatus, native_enum=False, length=20), default=MeetingStatus.draft
    )
    # Без FK на nominations: избегаем циклической ссылки meetings <-> nominations,
    # целостность победителя гарантирует сервисный слой.
    winner_nomination_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    nominations: Mapped[list[Nomination]] = relationship(
        back_populates="meeting", cascade="all, delete-orphan"
    )


class Nomination(Base):
    __tablename__ = "nominations"
    __table_args__ = (
        UniqueConstraint("meeting_id", "title_key", name="uq_nomination_per_meeting"),  # R7
        CheckConstraint("duration_min > 0", name="ck_duration_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    meeting_id: Mapped[int] = mapped_column(ForeignKey("meetings.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(200))
    title_key: Mapped[str] = mapped_column(String(220))  # "название в нижнем регистре::год"
    year: Mapped[int] = mapped_column(Integer)
    director: Mapped[str | None] = mapped_column(String(120), nullable=True)
    duration_min: Mapped[int] = mapped_column(Integer, default=100)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    proposed_by: Mapped[int] = mapped_column(ForeignKey("members.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)  # тай-брейк R9

    meeting: Mapped[Meeting] = relationship(back_populates="nominations")
    votes: Mapped[list[Vote]] = relationship(
        back_populates="nomination", cascade="all, delete-orphan"
    )


class Vote(Base):
    __tablename__ = "votes"
    __table_args__ = (UniqueConstraint("nomination_id", "member_id", name="uq_vote_member"),)  # R4

    id: Mapped[int] = mapped_column(primary_key=True)
    nomination_id: Mapped[int] = mapped_column(ForeignKey("nominations.id", ondelete="CASCADE"))
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id", ondelete="CASCADE"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    nomination: Mapped[Nomination] = relationship(back_populates="votes")
    member: Mapped[Member] = relationship(back_populates="votes")
