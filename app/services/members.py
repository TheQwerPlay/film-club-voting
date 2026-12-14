from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Member
from app.schemas import MemberCreate
from app.services.errors import DomainError, commit_or_conflict, not_found


def get_member(db: Session, member_id: int) -> Member:
    member = db.get(Member, member_id)
    if member is None:
        raise not_found("Участник", member_id)
    return member


def create_member(db: Session, data: MemberCreate) -> Member:
    email = data.email.lower()  # уникальность без учёта регистра
    if db.scalar(select(Member.id).where(Member.email == email)) is not None:
        raise DomainError("member_exists", f"Участник с email {email} уже зарегистрирован")
    member = Member(name=data.name, email=email, is_active=True)
    db.add(member)
    commit_or_conflict(db, "member_exists", f"Участник с email {email} уже зарегистрирован")
    db.refresh(member)
    return member


def list_members(db: Session, active_only: bool = False) -> list[Member]:
    stmt = select(Member).order_by(Member.id)
    if active_only:
        stmt = stmt.where(Member.is_active.is_(True))
    return list(db.scalars(stmt))
