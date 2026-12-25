"""Isolated loopback API for browser tests. No production credentials or stores."""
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
            ENVIRONMENT="test", BETA_INVITE_CODE="", HOURLY_OPERATIONS="1000",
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
        def generate(self, messages, **options):
            if messages[0].content.startswith("Answer questions about a saved"):
                return json.dumps({"answer": "Check the saved implementation excerpt.", "lines": [1]})
            if messages[0].content.startswith("Review a bounded"):
                data = json.loads(messages[-1].content)
                return json.dumps({"findings": [
                    {"line": int(n), "status": {"2":"implemented", "3":"unknown"}.get(n,"partial"),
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
            embeddings=[SimpleNamespace(values=[0.1, 0.2, 0.3])])


        from app.services import github
        def fake_read(repo, token, suffix="", **params):
            if not suffix:
                return {"id": 1, "full_name": "team/demo", "default_branch": "main"}
            if suffix == "/branches":
                return [{"name": "develop", "commit": {"sha": "a" * 40}}]
            if suffix == "/git/trees/" + "a" * 40:
                return {"truncated": False, "tree": [dict(path="src/demo.py", mode="100644",
                       type="blob", size=4, sha="b" * 40)]}
            assert suffix == "/git/blobs/" + "b" * 40
            return dict(sha="b" * 40, encoding="base64", content="dGVzdA==")

        github.read = fake_read
        uvicorn.run(app, host="127.0.0.1", port=8219, log_level="warning")


if __name__ == "__main__":
    main()
