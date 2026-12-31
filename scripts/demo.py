"""Start an isolated, loopback-only demo with external operations disabled."""
import os
from pathlib import Path
import secrets
import subprocess
import sys

if __name__ == "__main__":
    invitation = secrets.token_urlsafe(18)
    env = dict(os.environ, DEMO_ONLY="true", GEMINI_API_KEY="disabled",
               BETA_INVITE_CODE=invitation, NEXUS_PORT="3018")
    if sys.argv[1:] not in ([], ["stop"]):
        raise SystemExit("Usage: python3 scripts/demo.py [stop]")
    stop = len(sys.argv) > 1
    action = ["stop"] if stop else ["up", "--build", "--wait"]
    # This existing Compose ID owns the demo volume. Keep it fixed across releases.
    subprocess.run(["docker", "compose", "-f", "compose.yaml", "-p", "nexus-demo-180",
                    *action], check=True,
                   cwd=Path(__file__).resolve().parents[1], env=env)
    if stop:
        sys.exit(0)
    print("Open http://127.0.0.1:3018 and create an account.")
    print("Invitation for this run:", invitation)
    print("Select Explore demo. GitHub and Gemini operations are disabled.")
    print("Stop with python3 scripts/demo.py stop.")
