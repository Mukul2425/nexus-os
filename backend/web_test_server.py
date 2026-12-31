"""Isolated loopback API for browser tests. No production credentials or stores."""
import base64
import os
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from alembic import command
from alembic.config import Config
import uvicorn


def main():
    with TemporaryDirectory(prefix="nexus-web-") as folder:
        os.environ.update(
            DATABASE_URL=f"sqlite:///{folder}/web.db", GEMINI_API_KEY="offline",
            CHROMA_PATH=str(Path(folder) / "index"), ANONYMIZED_TELEMETRY="false",
            ENVIRONMENT="test", DEMO_ONLY="false", BETA_INVITE_CODE="", HOURLY_OPERATIONS="1000",
        )
        command.upgrade(Config("alembic.ini"), "head")
        from app.main import app
        from app.services.llm.gemini import GeminiProvider
        from app.services.rag.embeddings import client
        from app.schemas.llm import LLMResponse
        from types import SimpleNamespace

        async def stream(self, messages):
            yield "The pilot "
            yield "uses **SQLite**."

        GeminiProvider.stream = stream
        head = "a"
        def generate(self, messages, **options):
            nonlocal head
            if messages[0].content.startswith("Answer questions about a saved"):
                return json.dumps({"answer": "Check the saved implementation excerpt.", "lines": [1]})
            if messages[0].content.startswith("Review a bounded"):
                data = json.loads(messages[-1].content)
                if "file_starts" in data:
                    head = "c"
                return json.dumps({"findings": [
                    {"line": int(n), "status": "implemented" if any("def demo(" in t for t in data["snapshot"].values()) else {"2":"implemented", "3":"unknown"}.get(n,"partial"),
                     "reason": "Review the implementation.",
                     "evidence": [int(next(iter(data["snapshot"])))],
                     "next_step": "Check repository access." if n == "3" else "Verify registration on staging.",
                     "acceptance": "Run the tests."}
                    for n in data["roadmap"]
                ]})
            return '{"memories":[]}'

        GeminiProvider.generate = generate
        GeminiProvider.generate_with_tools = lambda *a, **kw: LLMResponse(text="Task completed.")
        client.models.embed_content = lambda **kw: SimpleNamespace(
            embeddings=[SimpleNamespace(values=[0.1, 0.2, 0.3]) for _ in kw["contents"]])


        from app.services import github
        def fake_read(repo, token, suffix="", **params):
            if not suffix:
                return {"id": 1, "full_name": "team/demo", "default_branch": "main"}
            if suffix == "/branches":
                return [{"name": "develop", "commit": {"sha": head * 40}}]
            if suffix == "/compare/" + "a"*40 + "..." + "c"*40:
                return dict(status="ahead", ahead_by=1, behind_by=0, commits=[
                    dict(sha="c"*40, commit=dict(message="Complete the demo"))])
            blob = ("b" if head=="a" else "d")*40
            code = "test" if head == "a" else (
                "def demo(project):\n"
                "    roadmap = project.load_roadmap()\n"
                "    findings = review(roadmap, project.files)\n"
                "    return project.save(findings)\n"
            )
            if suffix == "/git/trees/" + head * 40:
                return {"truncated": False, "tree": [dict(path="src/demo.py", mode="100644",
                       type="blob", size=len(code.encode()), sha=blob)]}
            assert suffix == "/git/blobs/" + blob
            return dict(sha=blob, encoding="base64", content=base64.b64encode(code.encode()).decode())

        github.read = fake_read
        uvicorn.run(app, host="127.0.0.1", port=8219, log_level="warning")


if __name__ == "__main__":
    main()
