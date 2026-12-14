from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Nomination, Vote
from app.schemas import VoteCreate, VoteOut
from app.services import meetings, members, nominations
from app.services.errors import DomainError, commit_or_conflict


def _count_member_votes(db: Session, meeting_id: int, member_id: int) -> int:
    """Голоса участника на встрече: связь с встречей идёт через номинацию."""
    return (
        db.scalar(
            select(func.count(Vote.id))
            .join(Nomination, Nomination.id == Vote.nomination_id)
            .where(Nomination.meeting_id == meeting_id, Vote.member_id == member_id)
        )
        or 0
    )


def cast_vote(db: Session, nomination_id: int, data: VoteCreate) -> VoteOut:
    nomination = nominations.get_nomination(db, nomination_id)  # 404
    member = members.get_member(db, data.member_id)  # 404
    meeting = meetings.get_meeting(db, nomination.meeting_id)

    meetings.ensure_voting_active(meeting)  # R1, R2
    if not member.is_active:  # R5
        raise DomainError("member_inactive", "Неактивный участник не может голосовать", 403)

    duplicate = db.scalar(
        select(Vote.id).where(Vote.nomination_id == nomination_id, Vote.member_id == member.id)
    )
    if duplicate is not None:  # R4
        raise DomainError("already_voted", "Участник уже голосовал за этот фильм")

    used = _count_member_votes(db, meeting.id, member.id)
    if used >= settings.max_votes_per_meeting:  # R3
        raise DomainError(
            "vote_limit_exceeded",
            f"Лимит голосов на встречу исчерпан ({settings.max_votes_per_meeting})",
        )

    vote = Vote(nomination_id=nomination_id, member_id=member.id)
    db.add(vote)
    commit_or_conflict(db, "already_voted", "Участник уже голосовал за этот фильм")
    db.refresh(vote)

    return VoteOut(
        id=vote.id,
        nomination_id=vote.nomination_id,
        member_id=vote.member_id,
        created_at=vote.created_at,
        votes_used=used + 1,
        votes_limit=settings.max_votes_per_meeting,
    )


def revoke_vote(db: Session, nomination_id: int, member_id: int) -> None:
    nomination = nominations.get_nomination(db, nomination_id)
    members.get_member(db, member_id)
    meeting = meetings.get_meeting(db, nomination.meeting_id)
    meetings.ensure_voting_active(meeting)  # R6

    vote = db.scalar(
        select(Vote).where(Vote.nomination_id == nomination_id, Vote.member_id == member_id)
    )
    if vote is None:
        raise DomainError("vote_not_found", "Голос этого участника за фильм не найден", 404)

    db.delete(vote)
    db.commit()
