from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import CONFLICT_RESPONSE, MemberCreate, MemberOut
from app.services import members as service

router = APIRouter(prefix="/api/members", tags=["members"])


@router.post(
    "",
    status_code=201,
    response_model=MemberOut,
    summary="Зарегистрировать участника",
    responses=CONFLICT_RESPONSE,
)
def create_member(payload: MemberCreate, db: Session = Depends(get_db)):
    return service.create_member(db, payload)


@router.get("", response_model=list[MemberOut], summary="Список участников клуба")
def list_members(
    active_only: bool = Query(False, description="только активные участники"),
    db: Session = Depends(get_db),
):
    return service.list_members(db, active_only)
