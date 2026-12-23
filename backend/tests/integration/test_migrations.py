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
