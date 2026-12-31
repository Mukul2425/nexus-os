import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import pytest

# The application constructs its stores at import time. Override even a
# developer's exported configuration before importing any application modules.
_workspace = TemporaryDirectory(prefix="nexus-tests-")
_root = Path(_workspace.name)
os.environ.update(
    ENVIRONMENT="test", HOSTED_PREVIEW="false", DEMO_ONLY="false", BETA_INVITE_CODE="", HOURLY_OPERATIONS="1000",
    LLM_PROVIDER="gemini",
    GEMINI_API_KEY="offline-tests",
    DATABASE_URL="sqlite://",
    CHROMA_PATH=str(_root / "chroma"),
    EVALUATION_CHROMA_PATH=str(_root / "evaluation"),
    EMBEDDING_CACHE_PATH=str(_root / "cache.json"),
    ANONYMIZED_TELEMETRY="false",
)

from google.genai.models import Models
from app.services.rag.vector_store import collection as documents
from app.services.memory.vector_store import collection as memories

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from fastapi.testclient import TestClient
from app.database.base import Base
from app.dependencies import get_db
from app.main import app


@pytest.fixture(autouse=True)
def offline_services(monkeypatch):
    def embed(*args, **kwargs):
        return SimpleNamespace(embeddings=[SimpleNamespace(values=[0.1, 0.2, 0.3]) for _ in kwargs["contents"]])

    def block_network(*args, **kwargs):
        pytest.fail("Unexpected network call in offline suite")

    monkeypatch.setattr(Models, "embed_content", embed)
    monkeypatch.setattr("socket.socket.connect", block_network)
    yield
    for collection in (documents, memories):
        ids = collection.get(include=[])["ids"]
        if ids:
            collection.delete(ids=ids)


TEST_DATABASE_URL = "sqlite://"


engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={
        "check_same_thread": False
    },
    poolclass=StaticPool,
)

TestingSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


@pytest.fixture
def db():

    Base.metadata.create_all(
        bind=engine
    )

    from app.models import User, Project

    session = TestingSessionLocal()
    session.add(User(id="test-user", username="tester", password_hash="unused"))
    session.flush()
    session.add(Project(id="test-project", name="First", owner_id="test-user"))
    session.commit()
    session.info["project_id"] = "test-project"

    try:
        yield session

    finally:
        session.close()

        Base.metadata.drop_all(
            bind=engine
        )


@pytest.fixture
def public_client(db):
    from app.api.auth import _attempts
    _attempts.clear()

    def override_get_db():

        try:
            yield db

        finally:
            pass

    app.dependency_overrides[
        get_db
    ] = override_get_db

    with TestClient(app) as client:

        yield client

    app.dependency_overrides.clear()


@pytest.fixture
def client(public_client, db):
    from app.api.auth import token_digest
    from app.models import LoginSession
    public_client.base_url = "http://testserver/api/v1/projects/test-project/"
    db.add(LoginSession(digest=token_digest("test-token"), user_id="test-user", expires_at=4102444800))
    db.commit()
    public_client.headers["Authorization"] = "Bearer test-token"
    return public_client
