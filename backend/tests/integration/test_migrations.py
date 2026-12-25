import sqlite3

import pytest
from alembic import command
from alembic.config import Config


@pytest.mark.parametrize("legacy", [False, True])
def test_upgrade(tmp_path, monkeypatch, legacy):
    path = tmp_path / "test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{path}")
    config = Config("alembic.ini")
    if legacy:
        command.upgrade(config, "101")
        with sqlite3.connect(path) as conn:
            conn.executescript("""
                DROP TABLE alembic_version;
                INSERT INTO conversations(id) VALUES ('legacy');
                INSERT INTO messages(id, conversation_id, role, content)
                    VALUES ('m', 'legacy', 'user', 'private');
                INSERT INTO memories VALUES ('old','note','semantic',3,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP);
            """)
    command.upgrade(config, "head")
    command.upgrade(config, "head")
    command.check(config)
    with sqlite3.connect(path) as conn:
        assert not conn.execute("PRAGMA foreign_key_check").fetchall()
        assert conn.execute("SELECT count(*) FROM users").fetchone() == (0,)
        if legacy:
            assert conn.execute("SELECT project_id FROM conversations").fetchone() == (None,)
            assert conn.execute("SELECT project_id FROM memories").fetchone() == (None,)
            assert conn.execute("SELECT content FROM messages").fetchone() == ("private",)


def test_fresh_install_across_sessions(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine, event
    from sqlalchemy.orm import Session

    from app.api.auth import _attempts
    from app.database.session import enforce_foreign_keys
    from app.dependencies import get_db
    from app.main import app

    url = f"sqlite:///{tmp_path / 'cold-start.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    command.upgrade(Config("alembic.ini"), "head")
    engine = create_engine(url)
    event.listen(engine, "connect", enforce_foreign_keys)

    def fresh_session():
        with Session(engine) as session:
            yield session

    _attempts.clear()
    app.dependency_overrides[get_db] = fresh_session
    try:
        with TestClient(app, base_url="http://testserver/api/v1/") as client:
            credentials = {"username": "coldstart", "password": "correct test passphrase"}
            assert client.post("auth/register", json=credentials).status_code == 201
            login = client.post("auth/login", json=credentials)
            client.headers["Authorization"] = "Bearer " + login.json()["access_token"]
            proj = client.post("projects", json={"name": "Pilot"}).json()["id"]
            url = f"projects/{proj}"
            doc = client.post(url + "/documents", files={"document": ("plan.md", b"example")})
            assert doc.status_code == 200
            assert client.delete(url).status_code == 409
            assert client.delete(url + "/documents/" + doc.json()["document_id"]).status_code == 204
            assert client.delete(url).status_code == 204
            assert client.get(url).status_code == 404
            assert client.post("auth/logout").status_code == 204
            assert client.get("projects").status_code == 401
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_continuity_upgrade_from_130(tmp_path, monkeypatch):
    import json
    from contextlib import closing

    path = tmp_path / "old.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{path}")
    config = Config("alembic.ini")
    command.upgrade(config, "130")
    original = json.dumps({"roadmap": {"id": "old", "version": 1}, "decisions": [],
                           "snapshot": {"id": "snapshot", "version": 1},
                           "findings": [{"line": 10, "milestone": "Original", "note": "Keep"}]})
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
        PRAGMA foreign_keys=ON;
        INSERT INTO users(id,username,password_hash) VALUES ('owner', 'user', 'unused');
        INSERT INTO projects(id,owner_id,name) VALUES ('project', 'owner', 'Private');
        INSERT INTO usage_windows VALUES ('owner', 42, 5);""")
        db.execute("INSERT INTO reviews(id,project_id,title,report) VALUES ('r','project','Plan',?)",
                   (original,))
        db.commit()
    command.upgrade(config, "head")
    command.check(config)
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT version_num FROM alembic_version").fetchone() == ("141",)
        assert db.execute("SELECT project_id, report FROM reviews").fetchone() == ("project", original)
        assert db.execute("SELECT used FROM usage_windows").fetchone() == (5,)
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        assert not db.execute("SELECT * FROM review_turns").fetchall()
        assert not db.execute("SELECT * FROM project_decisions").fetchall()
