"""Opt-in, six-review benchmark with at most two calls per review. Never import the user's workspace."""
import argparse
from base64 import b64decode
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from evaluation.continuity_smoke import CASES


def labels(repo, newer):
    # Fixed before generation. Only the first field of each triple goes to Gemini.
    if repo == "Mukul2425/nexus-os":
        items = [
            ("Provide a logout handler that deletes the current identity.", "implemented", "delete(identity)"),
            ("Define a usage_summary handler." , "implemented" if newer else "unknown", "def usage_summary"),
            ("Define a registration handler and accept an invitation field.",
             "implemented" if newer else "partial", "def register" if not newer else "invite"),
        ]
    elif repo == "pallets/flask":
        items = [
            ("Re-export the Blueprint class at package level.", "implemented", "import Blueprint"),
            ("Provide a module-level __getattr__ compatibility hook.", "unknown" if newer else "implemented",
             "def __getattr__"),
            ("Expose render_template and the experimental render_template_pdf helper together.",
             "partial", "import render_template "),
        ]
    else:
        items = [
            ("Expose the progressbar helper at package level.", "implemented", "import progressbar"),
            ("Import _BaseCommand for compatibility.", "unknown" if newer else "implemented", "import _BaseCommand"),
            ("Re-export both Command and the experimental CloudCommand class.", "partial", "import Command "),
        ]
    return items + [
        ("Demonstrate that integration tests passed on a hosted server.", "unknown", ""),
        ("Provide the pilot CSV export described in the supplied scope note.", "missing",
         "CSV export is not implemented"),
    ]


def score(expected, findings):
    by_line = {row["line"]: row for row in findings}
    scored = []
    for n, (question, status, marker) in enumerate(expected, 1):
        row = by_line.get(n, {})
        refs = row.get("evidence", [])
        actual = row.get("status", "no result")
        anchor = not refs if status == "unknown" else any(marker in r["text"] for r in refs)
        scored.append(dict(line=n, expected=status, actual=actual, correct=actual == status,
                           grounded=actual == status and anchor,
                           references=[r["line"] for r in refs]))
    return scored


def totals(rows):
    correct = sum(r["correct"] for r in rows)
    anchored = sum(r["grounded"] for r in rows)
    unsupported = sum(r["actual"] == "implemented" and not r["grounded"] for r in rows)
    return dict(items=len(rows), correct=correct, grounded=anchored, unsupported_implemented=unsupported,
                passed=len(rows) == 30 and correct >= 27 and anchored >= 27 and unsupported == 0)


def run():
    from app.database.session import SessionLocal
    from app.models import Document, DocumentVersion, Project, User
    from app.services.github import read
    from app.services.llm.gemini import GeminiProvider, MODEL_NAME
    from app.services.review import ReviewRequest, build_report
    from app.core.exceptions import NexusException

    runs = []
    with SessionLocal() as db:
        db.add(User(id="fixture", username="fixture", password_hash="unused"))
        db.flush()
        db.add(Project(id="pilot", name="Demo", owner_id="fixture"))
        db.flush()
        db.info["project_id"] = "pilot"
        for name in ("plan", "snapshot"):
            db.add(Document(id=name, project_id="pilot", name=name + ".txt", version=1))
        db.commit()
        provider = GeminiProvider()
        for repo, branch, path, before, after, *_ in CASES:
            for sha in (before, after):
                version = len(runs) + 1
                raw = read(repo, None, "/contents/" + path, ref=sha)
                assert raw["path"] == path and raw["size"] < 36000
                source = b64decode(raw["content"]).decode()
                source += "\nScope note for this benchmark only. CSV export is not implemented.\n"
                expected = labels(repo, sha == after)
                for _, target, marker in expected:
                    if marker:
                        assert (marker in source) == (target != "unknown"), (repo, marker)
                for name, text in (("plan", "\n".join(q[0] for q in expected)), ("snapshot", source)):
                    db.get(Document, name).version = version
                    db.add(DocumentVersion(document_id=name, version=version, chunks=1, content=text))
                db.commit()
                scope = ReviewRequest(roadmap_id="plan", roadmap_version=version, snapshot_id="snapshot",
                                      snapshot_version=version, lines=list(range(1, 6)))
                try:
                    review = build_report(db, scope, provider)
                    findings = review.report["findings"]
                    error = None
                except NexusException as exc:
                    db.rollback()
                    findings, error = [], exc.code
                rows = score(expected, findings)
                runs.append(dict(repo=repo, path=path, sha=sha, error=error, rows=rows))
                print(repo, sha[:8], [r["actual"] for r in rows], error, flush=True)
    return dict(model=MODEL_NAME, results=runs, totals=totals([r for run in runs for r in run["rows"]]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    from alembic import command
    from alembic.config import Config
    with TemporaryDirectory(prefix="nexus-accuracy-") as folder:
        os.environ.update(DATABASE_URL=f"sqlite:///{folder}/eval.db", CHROMA_PATH=f"{folder}/index",
                          ENVIRONMENT="evaluation", GEMINI_MAX_RETRIES="1", ANONYMIZED_TELEMETRY="false")
        command.upgrade(Config("alembic.ini"), "head")
        result = run()
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(result["totals"])
    raise SystemExit(0 if result["totals"]["passed"] else 1)
