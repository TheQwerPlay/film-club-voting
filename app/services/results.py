from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Meeting, MeetingStatus, Nomination, Vote
from app.schemas import MeetingResultsOut, StandingOut


def compute_results(
    db: Session, meeting: Meeting, *, finalize: bool | None = None
) -> MeetingResultsOut:
    """Итоги встречи. У открытой встречи winner=None: лидер виден по порядку standings."""
    if finalize is None:
        finalize = meeting.status == MeetingStatus.closed

    rows = db.execute(
        select(Nomination, func.count(Vote.id))
        .outerjoin(Vote, Vote.nomination_id == Nomination.id)
        .where(Nomination.meeting_id == meeting.id)
        .group_by(Nomination.id)
    ).all()

    # R9: больше голосов -> выше; при равенстве раньше номинирован -> выше; затем id.
    ordered = sorted(rows, key=lambda row: (-row[1], row[0].created_at, row[0].id))
    standings = [
        StandingOut(
            nomination_id=nom.id, title=nom.title, year=nom.year, votes=count, position=place
        )
        for place, (nom, count) in enumerate(ordered, start=1)
    ]

    voters = (
        db.scalar(
            select(func.count(func.distinct(Vote.member_id)))
            .join(Nomination, Nomination.id == Vote.nomination_id)
            .where(Nomination.meeting_id == meeting.id)
        )
        or 0
    )

    total_votes = sum(item.votes for item in standings)
    quorum_reached = voters >= settings.min_quorum  # R10

    winner = None
    if finalize and quorum_reached and standings and standings[0].votes > 0:
        winner = standings[0]

    return MeetingResultsOut(
        meeting_id=meeting.id,
        status=meeting.status,
        voting_deadline=meeting.voting_deadline,
        total_votes=total_votes,
        voters=voters,
        quorum_required=settings.min_quorum,
        quorum_reached=quorum_reached,
        winner=winner,
        standings=standings,
    )
