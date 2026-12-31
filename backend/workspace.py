"""Start a single local Nexus API against the same paired stores on every release."""
import argparse
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

BACKEND = Path(__file__).resolve().parent
WORKSPACE = BACKEND / "workspace"


def environment(folder):
    path = folder.resolve()
    env = dict(os.environ, DATABASE_URL="sqlite:///" + str(path / "nexus.db"),
               CHROMA_PATH=str(path / "chroma"), ANONYMIZED_TELEMETRY="false")
    env.setdefault("HOURLY_OPERATIONS", "10")
    return env


def check_pair(folder):
    for name, tables in [("nexus.db", {"users", "projects", "alembic_version"}),
                         ("chroma/chroma.sqlite3", {"collections"})]:
        path = folder / name
        if not path.is_file():
            raise ValueError(f"Missing {path}. Restore the complete workspace. "
                             "Use --init only for a new installation.")
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            actual = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not tables <= actual or db.execute("PRAGMA quick_check").fetchone() != ("ok",):
                raise ValueError(f"Invalid workspace store at {path}. Restore a paired backup.")


def migrate(folder):
    for args in (["upgrade", "head"], ["check"]):
        subprocess.run([sys.executable, "-m", "alembic", *args],
                       cwd=BACKEND, env=environment(folder), check=True)


def prepare(folder, initialize=False):
    if initialize:
        if folder.exists():
            raise ValueError(f"{folder} already exists. Omit --init to reopen it.")
        # Do not leave an empty workspace behind if setup fails.
        with TemporaryDirectory(dir=folder.parent) as temp:
            stage = Path(temp) / "workspace"
            stage.mkdir(mode=0o700)
            migrate(stage)
            subprocess.run([sys.executable, "-c",
                            "from app.services.memory import vector_store; "
                            "from app.services.rag import vector_store"],
                           cwd=BACKEND, env=environment(stage), check=True)
            check_pair(stage)
            stage.rename(folder)
    else:
        check_pair(folder)
        migrate(folder)
    return environment(folder)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--init", action="store_true", help="Explicitly create a fresh workspace once.")
    parser.add_argument("--check", action="store_true", help="Validate and migrate, then exit.")
    args = parser.parse_args()
    try:
        env = prepare(WORKSPACE, args.init)
    except (ValueError, sqlite3.DatabaseError) as exc:
        raise SystemExit(f"Workspace unavailable. {exc}") from None
    print(f"Local workspace · {WORKSPACE}", flush=True)
    if not args.check:
        os.chdir(BACKEND)
        os.execve(sys.executable, [sys.executable, "-m", "uvicorn", "app.main:app",
                                  "--host", "127.0.0.1", "--port", "8000", "--no-access-log"], env)
