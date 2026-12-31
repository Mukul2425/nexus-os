from contextlib import closing
import sqlite3

import pytest

from workspace import prepare


def test_missing_store_does_not_silently_create_accounts(tmp_path):
    folder = tmp_path / "workspace"
    with pytest.raises(ValueError, match="Missing"):
        prepare(folder)
    assert not folder.exists()


def test_reopen_preserves_account_across_migration_and_path_changes(tmp_path, monkeypatch):
    folder = tmp_path / "workspace"
    env = prepare(folder, initialize=True)
    with closing(sqlite3.connect(folder / "nexus.db")) as db:
        db.execute("INSERT INTO users (id, username, password_hash) VALUES ('a', 'sample', 'fixture')")
        # Simulate an earlier schema, just before the pilot column was added.
        db.execute("ALTER TABLE reviews DROP COLUMN pilot")
        db.execute("UPDATE alembic_version SET version_num = '150'")
        db.commit()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DATABASE_URL", "sqlite:///./wrong.db")
    monkeypatch.setenv("CHROMA_PATH", "./wrong-index")
    reopened = prepare(folder)
    assert reopened["DATABASE_URL"] == env["DATABASE_URL"]
    assert reopened["CHROMA_PATH"] == str(folder / "chroma")
    assert not (tmp_path / "wrong.db").exists()
    with closing(sqlite3.connect(folder / "nexus.db")) as db:
        assert db.execute("SELECT username FROM users").fetchall() == [("sample",)]
        assert db.execute("SELECT version_num FROM alembic_version").fetchone() == ("160",)
    with pytest.raises(ValueError, match="already exists"):
        prepare(folder, initialize=True)
    (folder / "chroma/chroma.sqlite3").rename(folder / "detached")
    with pytest.raises(ValueError, match="Missing"):
        prepare(folder)
    assert not (folder / "chroma/chroma.sqlite3").exists()
