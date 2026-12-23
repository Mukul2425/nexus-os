"""Run a live example through the project API in isolated stores."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from secrets import token_urlsafe

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient


def main():
    with TemporaryDirectory(prefix="nexus-review-") as folder:
        os.environ.update(DATABASE_URL=f"sqlite:///{folder}/review.db",
                          CHROMA_PATH=str(Path(folder) / "index"), ENVIRONMENT="evaluation")
        command.upgrade(Config("alembic.ini"), "head")
        from app.main import app

        public = Path(__file__).resolve().parents[2] / "frontend" / "public"
        with TestClient(app, base_url="http://testserver/api/v1/") as client:
            credentials = {"username": "pilot", "password": token_urlsafe(24)}
            client.post("auth/register", json=credentials).raise_for_status()
            login = client.post("auth/login", json=credentials).raise_for_status().json()
            client.headers["Authorization"] = "Bearer " + login["access_token"]
            project = client.post("projects", json={"name": "Example"}).raise_for_status().json()
            url = "projects/" + project["id"] + "/"

            def upload(name):
                return client.post(url + "documents", files={
                    "document": (name, (public / name).read_bytes())
                }).raise_for_status().json()["document_id"]

            data = dict(roadmap_id=upload("example-roadmap.md"), roadmap_version=1,
                        snapshot_id=upload("example-snapshot.txt"), snapshot_version=1,
                        lines=[1, 2, 3])
            result = client.post(url + "reviews", json=data).raise_for_status().json()
            saved = client.get(url + "reviews/" + result["id"]).raise_for_status().json()
            assert saved == result
            for row in saved["report"]["findings"]:
                if row["line"] == 3:
                    assert row["status"] == "unknown", "Partial files cannot establish MCP coverage"
                print("REVIEW", row["line"], row["status"], [e["line"] for e in row["evidence"]])


if __name__ == "__main__":
    main()
