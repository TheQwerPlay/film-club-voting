from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import (
    CONFLICT_RESPONSE,
    FORBIDDEN_RESPONSE,
    NOT_FOUND_RESPONSE,
    VoteCreate,
    VoteOut,
)
from app.services import nominations as nominations_service
from app.services import votes as votes_service

router = APIRouter(prefix="/api/nominations", tags=["nominations"])
VOTE_ERRORS = {**NOT_FOUND_RESPONSE, **CONFLICT_RESPONSE, **FORBIDDEN_RESPONSE}


@router.delete(
    "/{nomination_id}",
    status_code=204,
    summary="Снять номинацию без голосов",
    responses={**NOT_FOUND_RESPONSE, **CONFLICT_RESPONSE},
)
def delete_nomination(nomination_id: int, db: Session = Depends(get_db)) -> None:
    nominations_service.delete_nomination(db, nomination_id)


@router.post(
    "/{nomination_id}/votes",
    status_code=201,
    response_model=VoteOut,
    tags=["votes"],
    summary="Отдать голос за фильм",
    responses=VOTE_ERRORS,
)
def cast_vote(nomination_id: int, payload: VoteCreate, db: Session = Depends(get_db)):
    return votes_service.cast_vote(db, nomination_id, payload)


@router.delete(
    "/{nomination_id}/votes/{member_id}",
    status_code=204,
    tags=["votes"],
    summary="Отозвать свой голос",
    responses=VOTE_ERRORS,
)
def revoke_vote(nomination_id: int, member_id: int, db: Session = Depends(get_db)) -> None:
    votes_service.revoke_vote(db, nomination_id, member_id)
