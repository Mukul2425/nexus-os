"""Evaluate filename recommendations with public Git trees. No blob downloads or model calls."""
import json
import os
from pathlib import Path
import subprocess

CASES = [
    ("Mukul2425/nexus-os", "90248b8d3f66a59aac2c0194ad32e95d4ab733f4", [
        ("Register private accounts", "backend/app/api/auth.py"),
        ("Support document upload", "backend/app/api/documents.py"),
        ("Save engineering decisions", "backend/app/api/decisions.py"),
        ("Record conversations", "backend/app/api/conversation.py"),
    ]),
    ("pallets/flask", "d22bfcd4cfe3b93daddfce8521f77447ca8d6b84", [
        ("Load sessions", "src/flask/sessions.py"),
        ("Add CLI command", "src/flask/cli.py"),
        ("Render HTML templates", "src/flask/templating.py"),
        ("Handle blueprint registration", "src/flask/blueprints.py"),
    ]),
    ("pallets/click", "4b302e62fd7b8bb3904209876d4ad3938172c87e", [
        ("Shell completion", "src/click/shell_completion.py"),
        ("Improve help formatting", "src/click/formatting.py"),
        ("Handle exceptions", "src/click/exceptions.py"),
        ("Isolate command testing", "src/click/testing.py"),
    ]),
]


def main():
    os.environ["GEMINI_API_KEY"] = "disabled"
    from app.services.github import read
    from app.services.repository_mcp import eligible

    trees = []
    for repo, sha, queries in CASES:
        tree = read(repo, None, "/git/trees/" + sha, recursive="1")
        if tree["truncated"]:
            raise ValueError("Incomplete tree")
        rows = [dict(path=r["path"], size=r["size"], blob_id=r["sha"])
                for r in tree["tree"] if eligible(r)]
        trees.append(dict(repo=repo, sha=sha, files=rows, queries=queries))
    script = Path(__file__).resolve().parents[2] / "frontend/evaluate-discovery.mjs"
    subprocess.run(["node", script], input=json.dumps(trees), text=True, check=True)


if __name__ == "__main__":
    main()
