"""Compare historical public code with a deterministic provider. Never execute retrieved text."""
from base64 import b64decode
import json
import os
from tempfile import TemporaryDirectory

from alembic import command
from alembic.config import Config


# Each predicate concerns a specific line of code, not behavior of an entire repository.
CASES = [
    ("Mukul2425/nexus-os", "develop", "backend/app/api/auth.py",
     "8affeada67442457e5a1c2a683abde008483de19", "fdb8a6f4b0f548719578da101919955f14b10a77",
     "def register(credentials: Registration,", "def register(", "completed"),
    ("pallets/flask", "main", "src/flask/__init__.py",
     "293041a290178dc1d526075372960c3ca589d366", "d22bfcd4cfe3b93daddfce8521f77447ca8d6b84",
     "def __getattr__(", None, "evidence lost"),
    ("pallets/click", "main", "src/click/__init__.py",
     "23c6b93077936e08d82f69a65d78deb274e1d6b1", "4b302e62fd7b8bb3904209876d4ad3938172c87e",
     "from .core import _BaseCommand", None, "evidence lost"),
]


class MarkerCheck:
    def __init__(self, target, partial):
        self.target, self.partial = target, partial

    def generate(self, messages, **kwargs):
        lines = json.loads(messages[-1].content)["snapshot"]
        status, evidence = "unknown", []
        for marker, label in [(self.target, "implemented"), (self.partial, "partial")]:
            if marker:
                hit = next((int(n) for n, text in lines.items() if text.strip().startswith(marker)), None)
                if hit:
                    status, evidence = label, [hit]
                    break
        return json.dumps({"findings": [dict(line=1, status=status, evidence=evidence,
                          reason="Static marker check", next_step="Verify behavior",
                          acceptance="Run a targeted test")]})


def run():
    from app.database.session import SessionLocal
    from app.models import Document, DocumentVersion, Project, User
    from app.services.continuity import comparison, dashboard
    from app.services.github import read
    from app.services.review import RoadmapScope, build_report

    with SessionLocal() as db:
        db.add(User(id="fixture", username="fixture", password_hash="unused"))
        db.flush()
        db.add(Project(id="pilot", name="Pilot", owner_id="fixture"))
        db.flush()
        db.info["project_id"] = "pilot"
        db.add(Document(id="plan", project_id="pilot", name="plan.md", version=1))
        db.flush()
        scope = RoadmapScope(roadmap_id="plan", roadmap_version=1, lines=[1])
        for index, (repo, branch, path, previous, current, marker, partial, expected) in enumerate(CASES, 1):
            scope.roadmap_version = index
            db.get(Document, "plan").version = index
            db.add(DocumentVersion(document_id="plan", version=index, chunks=1,
                                   content="[CODE-1] Check prefix " + marker))
            db.commit()
            for sha in (previous, current):
                file = read(repo, None, "/contents/" + path, ref=sha)
                assert file["path"] == path and file["size"] <= 36000
                text = b64decode(file["content"]).decode()
                result = build_report(db, scope, MarkerCheck(marker, partial),
                                      revision=dict(repository=repo, branch=branch, sha=sha),
                                      files={path: text})
                finding = result.report["findings"][0]
                for excerpt in finding["evidence"]:
                    number = excerpt["source_line"]
                    assert text.splitlines()[number-1] == excerpt["text"]
                    assert excerpt["url"] == f"https://github.com/{repo}/blob/{sha}/{path}#L{number}"
                print(repo, sha[:10], finding["status"], [e["source_line"] for e in finding["evidence"]])
                if sha == previous:
                    assert comparison(db, result)["baseline"] is None
            delta = comparison(db, result)
            assert delta["baseline"]["revision"] == previous
            assert delta["totals"] == {expected: 1}
            assert len(dashboard(db)["trend"]) == 2
            print("PASS", repo, expected)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="nexus-continuity-") as folder:
        os.environ.update(DATABASE_URL=f"sqlite:///{folder}/nexus.db", CHROMA_PATH=f"{folder}/chroma",
                          ENVIRONMENT="test", GEMINI_API_KEY="offline", ANONYMIZED_TELEMETRY="false")
        command.upgrade(Config("alembic.ini"), "head")
        run()
