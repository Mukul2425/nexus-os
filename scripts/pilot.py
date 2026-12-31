"""Run an invitation-only local pilot after installing both apps and building Next.js."""
import argparse
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import sleep

from check_recovery import backend, root, server


def run(folder: Path, connected: bool, check: bool):
    if not (root / "frontend/.next/BUILD_ID").is_file():
        raise SystemExit("Build the frontend first with npm run build.")
    for port in (8616, 3616):
        with socket.socket() as guard:
            guard.bind(("127.0.0.1", port))
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    invitation = secrets.token_urlsafe(18)
    api_env = dict(os.environ, ENVIRONMENT="beta", DEMO_ONLY=str(not connected).lower(),
                   BETA_INVITE_CODE=invitation, HOURLY_OPERATIONS="10",
                   DATABASE_URL="sqlite:///" + str(folder / "nexus.db"),
                   CHROMA_PATH=str(folder / "chroma"), ANONYMIZED_TELEMETRY="false")
    if not connected:
        api_env["GEMINI_API_KEY"] = "disabled"
    web_env = dict(os.environ, NEXT_TELEMETRY_DISABLED="1", NEXUS_API_URL="http://127.0.0.1:8616")
    for key in ("GEMINI_API_KEY", "BETA_INVITE_CODE", "DATABASE_URL", "CHROMA_PATH"):
        web_env.pop(key, None)
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"],
                   cwd=backend, env=api_env, check=True)
    with server([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1",
                 "--port", "8616", "--no-access-log"], backend, api_env, "8616/health/ready") as api, server(
            ["node", "node_modules/next/dist/bin/next", "start", "-H", "127.0.0.1", "-p", "3616"],
            root / "frontend", web_env, "3616/") as web:
        if check:
            for stage in ("create", "verify"):
                subprocess.run([sys.executable, "scripts/pilot_smoke.py", stage], cwd=root,
                               env=dict(api_env, NEXUS_PORT="3616"), check=True)
            return
        print("Connected pilot. Provider charges may apply." if connected else
              "Demo mode. External operations are disabled.")
        print("Open http://127.0.0.1:3616 and register with invitation", invitation, flush=True)
        print("Press Ctrl+C to stop. Existing accounts can sign in after restarting.", flush=True)
        while web.poll() is None and api.poll() is None:
            sleep(1)
        raise SystemExit("Pilot service exited unexpectedly.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--connected", action="store_true", help="Enable live GitHub and model calls.")
    mode.add_argument("--check", action="store_true", help="Test the demo with disposable data and exit.")
    args = parser.parse_args()
    try:
        if args.check:
            with TemporaryDirectory() as temp:
                run(Path(temp), False, True)
        else:
            profile = "pilot" if args.connected else "demo"
            folder = backend / profile
            # Preserve existing installations. Never pick a different profile by recency.
            legacy = sorted(backend.glob(profile + "_v[0-9]*"))
            if not folder.exists() and legacy:
                choices = ", ".join(p.name for p in legacy)
                raise SystemExit(f"Found previous stores ({choices}). Restore one to {folder} "
                                 "using the paired backup guide in backend/README.md.")
            if folder.exists():
                for name in ("nexus.db", "chroma/chroma.sqlite3"):
                    if not (folder / name).is_file():
                        raise SystemExit(f"Incomplete pilot storage in {folder}. Restore both stores.")
            run(folder, args.connected, False)
    except KeyboardInterrupt:
        pass
