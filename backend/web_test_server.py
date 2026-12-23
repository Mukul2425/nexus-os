"""Isolated loopback API for browser tests. No production credentials or stores."""
import os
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
            ENVIRONMENT="test",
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
        GeminiProvider.generate = lambda *a, **kw: '{"memories":[]}'
        GeminiProvider.generate_with_tools = lambda *a, **kw: LLMResponse(text="Task completed.")
        client.models.embed_content = lambda **kw: SimpleNamespace(
            embeddings=[SimpleNamespace(values=[0.1, 0.2, 0.3])])


        uvicorn.run(app, host="127.0.0.1", port=8219, log_level="warning")


if __name__ == "__main__":
    main()
