"""Run the isolated beta on loopback. --publish opens one ngrok HTTPS endpoint."""
import argparse
from contextlib import contextmanager, nullcontext
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from queue import Empty, Queue
import re
import signal
import socket
import subprocess
import sys
from threading import Thread
from time import monotonic, sleep
from urllib.request import urlopen

from check_recovery import backend, root, server

sys.path.insert(0, str(backend))
import hosted

WEB = 3610
API = 8610
LOCAL = f"http://127.0.0.1:{WEB}"


def clean_env():
    return {k: os.environ[k] for k in ("HOME", "PATH", "LANG", "TMPDIR") if k in os.environ}


def inspect_agent(stream, queue):
    for line in stream:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        url = row.get("url", "")
        if row.get("msg") == "started tunnel" and isinstance(url, str) and url.startswith("https://"):
            queue.put(url)
        error = re.search(r"ERR_NGROK_\d+", line)
        if error:
            queue.put(error.group())
    queue.put("agent stopped")


@contextmanager
def tunnel():
    proc = subprocess.Popen(["ngrok", "http", LOCAL, "--inspect=false",
                             "--log=stdout", "--log-format=json"],
                            env=clean_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True)
    messages = Queue()
    Thread(target=inspect_agent, args=(proc.stdout, messages), daemon=True).start()
    try:
        try:
            value = messages.get(timeout=30)
        except Empty:
            raise RuntimeError("No HTTPS endpoint reported by ngrok.") from None
        if not re.fullmatch(r"https://[a-z0-9-]+\.ngrok-free\.(?:app|dev)", value):
            reason = value if value.startswith("ERR_NGROK_") else "No free development domain"
            raise RuntimeError(f"Tunnel unavailable. {reason}.")
        yield value, proc
    finally:
        proc.terminate()
        proc.wait(timeout=15)


def status(home, state, origin=None, failures=0):
    temp = home / "state.tmp"
    temp.write_text(json.dumps(dict(state=state, origin=origin, failures=failures,
                                    checked=datetime.now(timezone.utc).isoformat(),
                                    pid=os.getpid()), indent=2) + "\n")
    temp.replace(home / "status.json")


@contextmanager
def services(home, publish=False, test_origin=None):
    with hosted.exclusive(home):
        for port in (API, WEB):
            with socket.socket() as guard:
                guard.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                guard.bind(("127.0.0.1", port))
        if not (root / "frontend/.next/BUILD_ID").is_file():
            raise RuntimeError("Build the production frontend first.")
        status(home, "starting")
        try:
            env = hosted.prepare(home)
            api_cmd = [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1",
                       "--port", str(API), "--no-access-log", "--no-proxy-headers"]
            web_cmd = ["node", "node_modules/next/dist/bin/next", "start", "-H", "127.0.0.1",
                       "-p", str(WEB)]
            with server(api_cmd, home, env, f"{API}/health/ready") as api:
                bridge = tunnel() if publish else nullcontext((test_origin, None))
                with bridge as (origin, agent):
                    config = dict(clean_env(), NEXT_TELEMETRY_DISABLED="1",
                                  NEXUS_API_URL=f"http://127.0.0.1:{API}")
                    if origin:
                        config["NEXUS_PUBLIC_ORIGIN"] = origin
                    with server(web_cmd, root / "frontend", config, f"{WEB}/health") as web:
                        status(home, "ready", origin or LOCAL)
                        yield origin or LOCAL, [p for p in (api, web, agent) if p]
        finally:
            status(home, "stopped")


def supervise(publish):
    home = hosted.HOME
    with services(home, publish) as (origin, processes):
        print("Beta URL", origin, flush=True)
        print("Invitation file", home / "invite.txt", flush=True)
        failures = 0
        due = monotonic()
        while all(proc.poll() is None for proc in processes):
            if monotonic() >= due:
                try:
                    with urlopen(LOCAL + "/health", timeout=5) as resp:
                        ok = json.load(resp) == {"ready": True}
                except (OSError, ValueError):
                    ok = False
                failures = 0 if ok else failures + 1
                status(home, "ready" if ok else "degraded", origin, failures)
                if failures >= 3:
                    raise RuntimeError("Three readiness checks failed. Stopping the beta.")
                due = monotonic() + 60
            sleep(1)
        raise RuntimeError("A beta process stopped unexpectedly.")


def stop(*_):
    raise KeyboardInterrupt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true", help="Share only the beta web port over HTTPS.")
    signal.signal(signal.SIGTERM, stop)
    try:
        supervise(parser.parse_args().publish)
    except KeyboardInterrupt:
        pass
