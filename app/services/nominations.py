from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import MeetingStatus, Nomination, Vote
from app.schemas import NominationCreate, NominationOut
from app.services import meetings, members
from app.services.errors import DomainError, commit_or_conflict, not_found


def make_title_key(title: str, year: int) -> str:
    """Ключ дедупликации: регистр и лишние пробелы не должны создавать дубликаты."""
    return f"{' '.join(title.lower().split())}::{year}"


def get_nomination(db: Session, nomination_id: int) -> Nomination:
    nomination = db.get(Nomination, nomination_id)
    if nomination is None:
        raise not_found("Номинация", nomination_id)
    return nomination


def create_nomination(db: Session, meeting_id: int, data: NominationCreate) -> Nomination:
    meeting = meetings.get_meeting(db, meeting_id)
    meetings.ensure_voting_active(meeting)  # R13 + R14

    proposer = members.get_member(db, data.proposed_by)
    if not proposer.is_active:  # R5
        raise DomainError("member_inactive", "Неактивный участник не может предлагать фильмы", 403)

    title_key = make_title_key(data.title, data.year)
    duplicate = db.scalar(
        select(Nomination.id).where(
            Nomination.meeting_id == meeting_id, Nomination.title_key == title_key
        )
    )
    if duplicate is not None:  # R7
        raise DomainError("nomination_duplicate", "Такой фильм уже предложен на эту встречу")

    nomination = Nomination(
        meeting_id=meeting_id,
        title=data.title,
        title_key=title_key,
        year=data.year,
        director=data.director,
        duration_min=data.duration_min,
        description=data.description,
        proposed_by=data.proposed_by,
    )
    db.add(nomination)
    commit_or_conflict(db, "nomination_duplicate", "Такой фильм уже предложен на эту встречу")
    db.refresh(nomination)
    return nomination


def list_nominations(db: Session, meeting_id: int) -> list[NominationOut]:
    meetings.get_meeting(db, meeting_id)  # 404, если встречи не существует
    rows = db.execute(
        select(Nomination, func.count(Vote.id))
        .outerjoin(Vote, Vote.nomination_id == Nomination.id)
        .where(Nomination.meeting_id == meeting_id)
        .group_by(Nomination.id)
        .order_by(Nomination.id)
    ).all()

    result: list[NominationOut] = []
    for nomination, votes_count in rows:
        item = NominationOut.model_validate(nomination)
        item.votes_count = votes_count
        result.append(item)
    return result


def delete_nomination(db: Session, nomination_id: int) -> None:
    nomination = get_nomination(db, nomination_id)
    meeting = meetings.get_meeting(db, nomination.meeting_id)
    if meeting.status != MeetingStatus.open:
        raise DomainError("meeting_not_open", "Удалять номинации можно только в открытой встрече")

    votes_count = (
        db.scalar(select(func.count(Vote.id)).where(Vote.nomination_id == nomination_id)) or 0
    )
    if votes_count:  # R8
        raise DomainError(
            "nomination_has_votes",
            f"Нельзя удалить номинацию: за неё отдано голосов — {votes_count}",
        )

    db.delete(nomination)
    db.commit()
