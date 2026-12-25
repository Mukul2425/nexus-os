"""Copy a stopped pilot's paired stores to a new directory. Never replace live data."""
import argparse
import hashlib
import json
from contextlib import closing
from pathlib import Path
import shutil
import sqlite3
from tempfile import TemporaryDirectory


def inventory(folder):
    result = {}
    for name in ("nexus.db", "chroma"):
        root = folder / name
        for path in [root, *root.rglob("*")]:
            if path.is_symlink():
                raise ValueError("Symbolic links are not supported")
            if path.is_file():
                with path.open("rb") as stream:
                    result[path.relative_to(folder).as_posix()] = hashlib.file_digest(stream, "sha256").hexdigest()
    if "nexus.db" not in result or "chroma/chroma.sqlite3" not in result:
        raise ValueError("Both SQLite and Chroma are required")
    return result


def copy_stores(source: Path, target: Path, *, restore=False):
    if target.exists() or target.resolve().is_relative_to(source.resolve()):
        raise ValueError("Use a fresh destination outside the source")
    original = inventory(source)
    if restore and json.loads((source / "manifest.json").read_text()) != original:
        raise ValueError("Backup integrity check failed")
    with TemporaryDirectory(dir=target.parent) as temp:
        stage = Path(temp) / "workspace"
        stage.mkdir(mode=0o700)
        with closing(sqlite3.connect((source / "nexus.db").resolve().as_uri() + "?mode=ro", uri=True)) as db:
            with closing(sqlite3.connect(stage / "nexus.db")) as dest:
                db.backup(dest)
                if dest.execute("PRAGMA integrity_check").fetchone() != ("ok",):
                    raise ValueError("SQLite integrity check failed")
                if restore:
                    dest.execute("DELETE FROM login_sessions")
                    dest.commit()
        shutil.copytree(source / "chroma", stage / "chroma")
        copied = inventory(stage)
        if original != inventory(source) or any(copied.get(k) != v for k, v in original.items() if k != "nexus.db"):
            raise ValueError("Storage changed during copy. Stop all writers first.")
        if not restore:
            (stage / "manifest.json").write_text(json.dumps(copied, sort_keys=True))
        stage.rename(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["backup", "restore"])
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    copy_stores(args.source, args.destination, restore=args.action == "restore")
