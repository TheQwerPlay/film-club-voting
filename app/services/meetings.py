from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Meeting, MeetingStatus, utcnow
from app.schemas import MeetingCreate, MeetingResultsOut
from app.services.errors import DomainError, not_found
from app.services.results import compute_results


def get_meeting(db: Session, meeting_id: int) -> Meeting:
    meeting = db.get(Meeting, meeting_id)
    if meeting is None:
        raise not_found("Встреча", meeting_id)
    return meeting


def ensure_voting_active(meeting: Meeting) -> None:
    """Общий шлюз R1+R2 для голоса, отзыва голоса и номинации (R13/R14)."""
    if meeting.status != MeetingStatus.open:
        raise DomainError("meeting_not_open", "Голосование по встрече не открыто (статус не open)")
    if utcnow() > meeting.voting_deadline:
        raise DomainError("voting_deadline_passed", "Срок голосования истёк")


def create_meeting(db: Session, data: MeetingCreate) -> Meeting:
    meeting = Meeting(**data.model_dump(), status=MeetingStatus.draft)
    db.add(meeting)
    db.commit()
    db.refresh(meeting)
    return meeting


def list_meetings(db: Session, status: MeetingStatus | None = None) -> list[Meeting]:
    stmt = select(Meeting).order_by(Meeting.id.desc())
    if status is not None:
        stmt = stmt.where(Meeting.status == status)
    return list(db.scalars(stmt))


def open_meeting(db: Session, meeting_id: int) -> Meeting:
    meeting = get_meeting(db, meeting_id)
    if meeting.status != MeetingStatus.draft:
        raise DomainError("meeting_not_draft", "Открыть голосование можно только для встречи draft")
    meeting.status = MeetingStatus.open
    db.commit()
    db.refresh(meeting)
    return meeting


def close_meeting(db: Session, meeting_id: int) -> MeetingResultsOut:
    meeting = get_meeting(db, meeting_id)
    if meeting.status != MeetingStatus.open:  # R11: повторное закрытие тоже отсекается
        raise DomainError("meeting_not_open", "Закрыть можно только встречу в статусе open")

    meeting.status = MeetingStatus.closed
    results = compute_results(db, meeting, finalize=True)
    meeting.winner_nomination_id = results.winner.nomination_id if results.winner else None
    db.commit()
    return results


def cancel_meeting(db: Session, meeting_id: int) -> Meeting:
    meeting = get_meeting(db, meeting_id)
    if meeting.status in (MeetingStatus.closed, MeetingStatus.cancelled):
        raise DomainError(
            "meeting_not_cancellable", "Нельзя отменить завершённую или уже отменённую встречу"
        )
    meeting.status = MeetingStatus.cancelled
    db.commit()
    db.refresh(meeting)
    return meeting
