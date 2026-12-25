import sqlite3
from contextlib import closing

import pytest

from storage import copy_stores


def test_paired_restore(tmp_path):
    source, backup, copy = [tmp_path / name for name in ("live", "backup", "restored")]
    (source / "chroma").mkdir(parents=True)
    (source / "chroma/chroma.sqlite3").write_bytes(b"sample vectors")
    with closing(sqlite3.connect(source / "nexus.db")) as db:
        db.executescript("""
            CREATE TABLE login_sessions (id TEXT);
            INSERT INTO login_sessions VALUES ('old');
            CREATE TABLE reviews (content TEXT);
            INSERT INTO reviews VALUES ('keep');""")
    copy_stores(source, backup)
    copy_stores(backup, copy, restore=True)
    with closing(sqlite3.connect(copy / "nexus.db")) as db:
        assert db.execute("SELECT * FROM reviews").fetchone() == ("keep",)
        assert not db.execute("SELECT * FROM login_sessions").fetchall()
    assert (copy / "chroma/chroma.sqlite3").read_bytes() == b"sample vectors"
    with pytest.raises(ValueError, match="fresh destination"):
        copy_stores(backup, source, restore=True)
    (backup / "chroma/chroma.sqlite3").write_bytes(b"changed")
    with pytest.raises(ValueError, match="integrity"):
        copy_stores(backup, tmp_path / "other", restore=True)
