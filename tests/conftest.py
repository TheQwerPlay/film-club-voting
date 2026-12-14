"""Изолированное окружение: свежая БД на каждый тест + фабрики данных через API."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import models  # noqa: F401 — регистрация таблиц в Base.metadata
from app.database import Base, get_db
from app.main import app


@pytest.fixture()
def db_engine():
    engine = create_engine(
        "sqlite://",  # in-memory: быстро и изолированно
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,  # одно соединение для всех потоков TestClient
    )

    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_connection, _record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture()
def db_session(db_engine):
    factory = sessionmaker(bind=db_engine, autoflush=False, expire_on_commit=False)
    with factory() as session:
        yield session


@pytest.fixture()
def client(db_engine, db_session, monkeypatch):
    # /health ходит в БД через app.main.engine — подменяем и его
    monkeypatch.setattr("app.main.engine", db_engine)

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    # TestClient БЕЗ context manager: lifespan (init_db) не запускается
    # и не создаёт ./data/club.db — таблицы уже созданы фикстурой db_engine
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture()
def member_factory(client, db_session):
    def create(name="Участник", email=None, is_active=True):
        email = email or f"{uuid4().hex[:10]}@club.ru"
        resp = client.post("/api/members", json={"name": name, "email": email})
        assert resp.status_code == 201, resp.text
        member = resp.json()
        if not is_active:
            # В API нет деактивации — готовим состояние напрямую в БД (см. шаг 2)
            obj = db_session.get(models.Member, member["id"])
            obj.is_active = False
            db_session.commit()
        return member

    return create


@pytest.fixture()
def meeting_factory(client):
    def create(title="Субботний показ", *, opened=False, deadline_hours=24):
        now = datetime.now(UTC)
        payload = {
            "title": title,
            "voting_deadline": (now + timedelta(hours=deadline_hours)).isoformat(),
            "scheduled_at": (now + timedelta(hours=deadline_hours + 24)).isoformat(),
        }
        resp = client.post("/api/meetings", json=payload)
        assert resp.status_code == 201, resp.text
        meeting = resp.json()
        if opened:
            resp = client.post(f"/api/meetings/{meeting['id']}/open")
            assert resp.status_code == 200, resp.text
            meeting = resp.json()
        return meeting

    return create


@pytest.fixture()
def nomination_factory(client):
    def create(meeting_id, proposer_id, *, title="Прибытие", year=2016, **extra):
        payload = {"title": title, "year": year, "proposed_by": proposer_id, **extra}
        resp = client.post(f"/api/meetings/{meeting_id}/nominations", json=payload)
        assert resp.status_code == 201, resp.text
        return resp.json()

    return create
