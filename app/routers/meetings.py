from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import MeetingStatus
from app.schemas import (
    CONFLICT_RESPONSE,
    FORBIDDEN_RESPONSE,
    NOT_FOUND_RESPONSE,
    MeetingCreate,
    MeetingOut,
    MeetingResultsOut,
    NominationCreate,
    NominationOut,
)
from app.services import meetings as service
from app.services import nominations as nominations_service
from app.services.results import compute_results

router = APIRouter(prefix="/api/meetings", tags=["meetings"])
DETAIL_ERRORS = {**NOT_FOUND_RESPONSE, **CONFLICT_RESPONSE}


@router.post("", status_code=201, response_model=MeetingOut, summary="Создать встречу (draft)")
def create_meeting(payload: MeetingCreate, db: Session = Depends(get_db)):
    return service.create_meeting(db, payload)


@router.get("", response_model=list[MeetingOut], summary="Список встреч")
def list_meetings(
    status: MeetingStatus | None = Query(None, description="фильтр по статусу"),
    db: Session = Depends(get_db),
):
    return service.list_meetings(db, status)


@router.get(
    "/{meeting_id}",
    response_model=MeetingOut,
    summary="Детали встречи",
    responses=NOT_FOUND_RESPONSE,
)
def get_meeting(meeting_id: int, db: Session = Depends(get_db)):
    return service.get_meeting(db, meeting_id)


@router.post(
    "/{meeting_id}/open",
    response_model=MeetingOut,
    summary="Открыть приём номинаций и голосов",
    responses=DETAIL_ERRORS,
)
def open_meeting(meeting_id: int, db: Session = Depends(get_db)):
    return service.open_meeting(db, meeting_id)


@router.post(
    "/{meeting_id}/close",
    response_model=MeetingResultsOut,
    summary="Закрыть голосование и подвести итог",
    responses=DETAIL_ERRORS,
)
def close_meeting(meeting_id: int, db: Session = Depends(get_db)):
    return service.close_meeting(db, meeting_id)


@router.post(
    "/{meeting_id}/cancel",
    response_model=MeetingOut,
    summary="Отменить встречу",
    responses=DETAIL_ERRORS,
)
def cancel_meeting(meeting_id: int, db: Session = Depends(get_db)):
    return service.cancel_meeting(db, meeting_id)


@router.get(
    "/{meeting_id}/results",
    response_model=MeetingResultsOut,
    summary="Рейтинг, явка, кворум и победитель",
    responses=NOT_FOUND_RESPONSE,
)
def get_results(meeting_id: int, db: Session = Depends(get_db)):

    return compute_results(db, service.get_meeting(db, meeting_id))


@router.post(
    "/{meeting_id}/nominations",
    status_code=201,
    response_model=NominationOut,
    summary="Предложить фильм на встречу",
    responses={**DETAIL_ERRORS, **FORBIDDEN_RESPONSE},
)
def create_nomination(meeting_id: int, payload: NominationCreate, db: Session = Depends(get_db)):
    return nominations_service.create_nomination(db, meeting_id, payload)


@router.get(
    "/{meeting_id}/nominations",
    response_model=list[NominationOut],
    summary="Фильмы встречи с числом голосов",
    responses=NOT_FOUND_RESPONSE,
)
def list_nominations(meeting_id: int, db: Session = Depends(get_db)):
    return nominations_service.list_nominations(db, meeting_id)
