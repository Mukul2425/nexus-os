"""Read public Nexus files through the API with deterministic, offline inference."""
import json
import os
import secrets
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient


def locate_registration(messages, **kwargs):
    code = json.loads(messages[-1].content)["snapshot"]
    hit = next(int(n) for n, line in code.items() if line.startswith("def register("))
    return json.dumps({"findings": [{
        "line": 1, "status": "partial", "reason": "Found the registration handler.",
        "evidence": [hit], "next_step": "Test the route.", "acceptance": "Expect HTTP 201."
    }]})


def main():
    with TemporaryDirectory(prefix="nexus-github-") as folder:
        os.environ.update(DATABASE_URL=f"sqlite:///{folder}/test.db", CHROMA_PATH=str(Path(folder) / "index"),
                          GEMINI_API_KEY="offline", ENVIRONMENT="test", BETA_INVITE_CODE="",
                          HOURLY_OPERATIONS="30", ANONYMIZED_TELEMETRY="false")
        command.upgrade(Config("alembic.ini"), "head")
        from app.main import app

        with (TestClient(app, base_url="http://testserver/api/v1/") as client,
              patch("google.genai.models.Models.embed_content",
                    side_effect=lambda **kw: SimpleNamespace(embeddings=[SimpleNamespace(values=[0.1, 0.2, 0.3]) for _ in kw["contents"]])),
              patch("app.api.repository.create_llm_provider") as provider):
            provider.return_value.generate.side_effect = locate_registration
            credentials = {"username": "demo", "password": secrets.token_urlsafe(24)}
            client.post("auth/register", json=credentials).raise_for_status()
            login = client.post("auth/login", json=credentials).raise_for_status().json()
            client.headers["Authorization"] = "Bearer " + login["access_token"]
            project = client.post("projects", json={"name": "Nexus"}).raise_for_status().json()
            url = "projects/" + project["id"] + "/"
            roadmap = client.post(url + "documents", files={
                "document": ("plan.md", b"Support account registration.")
            }).raise_for_status().json()
            source = url + "repository"
            repo = "Mukul2425/nexus-os"
            client.put(source, json={"repository": repo}).raise_for_status()
            branches = client.get(source + "/branches").raise_for_status().json()
            sha = next(b["sha"] for b in branches if b["name"] == "develop")
            pin = dict(repository=repo, branch="develop", sha=sha)
            tree = client.post(source + "/tree", json=pin).raise_for_status().json()
            path = "backend/app/api/auth.py"
            assert path in {row["path"] for row in tree}
            scope = dict(roadmap_id=roadmap["document_id"], roadmap_version=1, lines=[1],
                         selection=dict(pin, paths=["backend/app/api/conversation.py", path]))
            result = client.post(source + "/reviews", json=scope).raise_for_status().json()
            check = client.post(source + "/changes", json={"review_id": result["id"]})
            delta = check.raise_for_status().json()
            assert delta["base"] == delta["pin"]["sha"] == sha and not delta["affected"]
            assert [row["status"] for row in delta["files"]] == ["unchanged", "unchanged"]
            print("PASS unchanged revision check for two selected files")
            def refresh():
                return client.post(source + "/index", json=scope["selection"]).raise_for_status().json()
            assert refresh()["fetched"] == 2
            index = refresh()
            assert index["reused"] == 2 and not index["fetched"]
            indexed = dict(pin, index_id=index["index_id"])
            hits = client.post(source + "/search", json=dict(indexed, query="register")).raise_for_status().json()
            assert hits["hits"][0]["path"] == path
            request = dict(indexed, roadmap_id=scope["roadmap_id"], roadmap_version=1, lines=[1])
            plan = client.post(source + "/guide", json=request).raise_for_status().json()
            assert plan["matches"][0]["direct"] and path in plan["matches"][0]["paths"]
            print("PASS cached both files, ranked the registration handler first and previewed", plan["line_count"], "lines")
            client.delete(source).raise_for_status()
            assert client.post(source + "/reviews", json=scope).status_code == 403
            saved = client.get(url + "reviews/" + result["id"]).raise_for_status().json()
            assert result == saved
            evidence = result["report"]["findings"][0]["evidence"][0]
            assert evidence["path"] == path and evidence["text"].startswith("def register(")
            assert evidence["url"] == f"https://github.com/{repo}/blob/{sha}/{path}#L{evidence['source_line']}"
            assert provider.return_value.generate.call_count == 1
            print(len(tree), "eligible files. Saved, disconnected, access denied and reopened", evidence["url"])


if __name__ == "__main__":
    main()
