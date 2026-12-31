"""Manage the invite-only beta's local data. Never use the personal workspace."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import os
from pathlib import Path
import secrets
import subprocess
import sys
from tempfile import TemporaryDirectory

from storage import copy_stores
from workspace import BACKEND, check_pair

HOME = BACKEND.parent / ".nexus-beta"


@contextmanager
def exclusive(home):
    home.mkdir(mode=0o700, exist_ok=True)
    if home.is_symlink() or home.stat().st_mode & 0o077:
        raise ValueError("Beta directory must be private (0700).")
    with (home / "lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("Stop the running beta before changing its stores.") from None
        yield


def rotate(home):
    with TemporaryDirectory(dir=home) as tmp:
        target = Path(tmp) / "invite.txt"
        target.write_text(secrets.token_urlsafe(24) + "\n")
        target.chmod(0o600)
        target.replace(home / "invite.txt")


def api_env(path, invite):
    return dict(PATH=os.environ["PATH"], HOME=os.environ["HOME"], PYTHONPATH=str(BACKEND),
                DATABASE_URL="sqlite:///" + str(path / "nexus.db"), CHROMA_PATH=str(path / "chroma"),
                ENVIRONMENT="beta", HOSTED_PREVIEW="true", DEMO_ONLY="true", GEMINI_API_KEY="disabled",
                BETA_INVITE_CODE=invite, HOURLY_OPERATIONS="10", ANONYMIZED_TELEMETRY="false")


def initialize(home):
    if (home / "store").exists() or (home / "invite.txt").exists():
        raise ValueError("Existing beta detected. Reopen it or restore a backup.")
    with TemporaryDirectory(dir=home) as tmp:
        path = Path(tmp)
        env = api_env(path, secrets.token_urlsafe(24))
        migrate(env)
        subprocess.run([sys.executable, "-c", "import app.main"], cwd=path, env=env, check=True)
        check_pair(path)
        path.rename(home / "store")
    rotate(home)


def migrate(env):
    for cmd in (["upgrade", "head"], ["check"]):
        subprocess.run([sys.executable, "-m", "alembic", *cmd], cwd=BACKEND, env=env, check=True)


def checkpoint(home):
    source = home / "store"
    check_pair(source)
    backups = home / "backups"
    backups.mkdir(mode=0o700, exist_ok=True)
    target = backups / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    copy_stores(source, target)
    check_pair(target)
    return target


def restore(home, backup):
    target = home / "store"
    copy_stores(backup, target, restore=True)
    check_pair(target)
    rotate(home)


def prepare(home):
    invite = (home / "invite.txt").read_text().strip()
    if len(invite) < 24:
        raise ValueError("Rotate the beta invitation before starting.")
    print("Pre-start backup", checkpoint(home), flush=True)
    env = api_env(home / "store", invite)
    migrate(env)
    return env


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["init", "rotate", "backup", "restore", "check"])
    parser.add_argument("source", type=Path, nargs="?")
    args = parser.parse_args()
    if (args.action == "restore") != bool(args.source):
        parser.error("Only restore takes a backup path.")
    with exclusive(HOME):
        if args.action == "init":
            initialize(HOME)
        elif args.action == "rotate":
            check_pair(HOME / "store")
            rotate(HOME)
        elif args.action == "backup":
            print(checkpoint(HOME))
        elif args.action == "restore":
            restore(HOME, args.source)
        else:
            check_pair(HOME / "store")
        print("Beta data directory", HOME)
