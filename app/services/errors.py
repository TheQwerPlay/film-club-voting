from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session


class DomainError(Exception):
    """Нарушение бизнес-правила. Маппинг в HTTP — в app.main."""

    def __init__(self, code: str, message: str, status_code: int = 409) -> None:
        self.code = code
        self.message = message
        self.status_code = status_code
        super().__init__(message)


def not_found(entity: str, entity_id: int) -> DomainError:
    return DomainError("not_found", f"{entity} с id={entity_id} не найден", 404)


def commit_or_conflict(db: Session, code: str, message: str) -> None:
    """Страховка от гонки: UNIQUE-констрейнт в БД ловит параллельные вставки."""
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DomainError(code, message, 409) from exc
