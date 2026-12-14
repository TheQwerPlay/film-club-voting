from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker

from app import database
from app.main import app


def test_lifespan_creates_schema(tmp_path, monkeypatch):
    db_file = tmp_path / "nested" / "club.db"
    url = f"sqlite:///{db_file.as_posix()}"
    engine = create_engine(url, connect_args={"check_same_thread": False})

    monkeypatch.setattr(database, "engine", engine)
    monkeypatch.setattr(database, "SessionLocal", sessionmaker(bind=engine, expire_on_commit=False))
    monkeypatch.setattr(database.settings, "database_url", url)
    monkeypatch.setattr("app.main.engine", engine)

    with TestClient(app) as client:  # с context manager запускается lifespan → init_db()
        assert client.get("/health").json() == {"status": "ok", "database": "ok"}
        assert client.get("/api/members").json() == []  # идёт через настоящий get_db

    assert db_file.exists()
    assert "meetings" in inspect(engine).get_table_names()
    engine.dispose()
