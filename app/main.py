from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from sqlalchemy import text

from app.config import settings
from app.database import engine, init_db
from app.routers import meetings, members, nominations
from app.services.errors import DomainError

TAGS_METADATA = [
    {"name": "system", "description": "Служебные эндпоинты: живость сервиса и подключение к БД."},
    {"name": "members", "description": "Участники киноклуба: номинируют фильмы и голосуют."},
    {
        "name": "meetings",
        "description": "Встречи клуба. Жизненный цикл: draft → open → closed / cancelled. "
                       "Здесь же рейтинг, явка и кворум.",
    },
        {
        "name": "nominations",
        "description": "Предложенные фильмы. "
        "Дубликат (название без учёта регистра + год) запрещён.",
    },
    {
        "name": "votes",
        "description": "Голоса: до 3 на участника на встречу, не более одного за фильм, "
                       "отзыв возможен пока голосование открыто.",
    },
]

def custom_operation_id(route: APIRoute) -> str:
    """operationId = имя функции: create_member вместо create_member_api_members_post."""
    return route.name

@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Film Club Voting API",
    version="1.0.0",
    description=(
        "Голосование за фильм в киноклубе: участники, встречи, номинации, голоса, итоги. "
        "Правила: до 3 голосов на участника, кворум 2 проголосовавших, "
        "при ничьей побеждает раньше номинированный фильм."
    ),
    lifespan=lifespan,
    servers=[{"url": "http://localhost:8000", "description": "Локальный сервер"}],
    openapi_tags=TAGS_METADATA,             # новое
    generate_unique_id_function=custom_operation_id,  # новое    
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(members.router)
app.include_router(meetings.router)
app.include_router(nominations.router)


@app.exception_handler(DomainError)
def handle_domain_error(_: Request, exc: DomainError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": exc.code, "message": exc.message}},
    )


@app.exception_handler(RequestValidationError)
def handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "validation_error",
                "message": "Некорректные данные запроса",
                "details": jsonable_encoder(exc.errors()),
            }
        },
    )


@app.get("/health", tags=["system"], summary="Проверка работоспособности")
def health() -> dict[str, str]:
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok", "database": "ok"}
