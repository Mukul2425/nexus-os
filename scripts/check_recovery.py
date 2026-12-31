"""Run after building the web app, using the backend virtual environment."""
from contextlib import contextmanager
import os
from pathlib import Path
import secrets
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import sleep
from urllib.error import URLError
from urllib.request import urlopen

root = Path(__file__).resolve().parents[1]
backend = root / "backend"
python = sys.executable


@contextmanager
def server(command, cwd, env, health):
    proc = subprocess.Popen(command, cwd=cwd, env=env)
    try:
        for _ in range(120):
            if proc.poll() is not None:
                raise RuntimeError("Server exited early")
            try:
                with urlopen("http://127.0.0.1:" + health, timeout=2):
                    break
            except (URLError, TimeoutError):
                sleep(0.25)
        else:
            raise RuntimeError("Server unavailable")
        yield proc
    finally:
        proc.terminate()
        proc.wait(timeout=20)


def check(folder, stage, env):
    local = dict(env, DATABASE_URL="sqlite:///" + str(folder / "nexus.db"),
                 CHROMA_PATH=str(folder / "chroma"))
    for args in (["upgrade", "head"], ["current"], ["check"]):
        subprocess.run([python, "-m", "alembic", *args], cwd=backend, env=local, check=True)
    with server([python, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8515"],
                backend, local, "8515/health/ready"):
        subprocess.run([python, "scripts/pilot_smoke.py", stage], cwd=root, env=local, check=True)


if __name__ == "__main__":
    env = dict(os.environ, ENVIRONMENT="beta", DEMO_ONLY="true", GEMINI_API_KEY="disabled",
               BETA_INVITE_CODE=secrets.token_urlsafe(18), NEXUS_PORT="3515",
               NEXUS_API_URL="http://127.0.0.1:8515", ANONYMIZED_TELEMETRY="false",
               NEXT_TELEMETRY_DISABLED="1")
    with TemporaryDirectory() as folder, server(
        ["node", "node_modules/next/dist/bin/next", "start", "-H", "127.0.0.1", "-p", "3515"],
        root / "frontend", env, "3515/"
    ):
        stores = Path(folder)
        (stores / "initial").mkdir()
        check(stores / "initial", "create", env)
        for op, src, dst in [("backup", "initial", "copy"), ("restore", "copy", "restored")]:
            subprocess.run([python, "storage.py", op, stores / src, stores / dst],
                           cwd=backend, env=env, check=True)
        for name, expected in [("initial", 1), ("restored", 0)]:
            db = sqlite3.connect(stores / name / "nexus.db")
            try:
                assert db.execute("SELECT count(*) FROM login_sessions").fetchone() == (expected,)
            finally:
                db.close()
        check(stores / "restored", "verify", env)
        # Reopen the same pair on a new API process with a fresh browser session.
        check(stores / "restored", "verify", env)
        print("Passed re-login after restart")
