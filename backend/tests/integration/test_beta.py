from unittest.mock import patch

from pydantic import SecretStr

from app.core.config import settings


def test_invite(public_client, monkeypatch):
    monkeypatch.setattr(settings, "BETA_INVITE_CODE", SecretStr("test invitation"))
    data = dict(username="demo", password="Sample password for tests")
    path = "/api/v1/auth/register"
    assert public_client.post(path, json=data).status_code == 403
    data["invite"] = "wrong"
    assert public_client.post(path, json=data).status_code == 403
    data["invite"] = "test invitation"
    response = public_client.post(path, json=data)
    assert response.status_code == 201 and data["invite"] not in response.text


def test_budget_reservations(client, db, monkeypatch):
    from app.services.budget import usage
    monkeypatch.setattr(settings, "HOURLY_OPERATIONS", 1)
    assert client.get("documents").status_code == 200
    assert client.get("repository/branches").status_code == 403
    assert client.get("repository/branches").status_code == 429
    assert client.get("reviews").status_code == 200
    assert client.delete("repository").status_code == 204
    assert usage(db, "test-user")["used"] == 1
    assert usage(db, "another")["used"] == 0
    with patch("app.services.budget.time.time", return_value=4000000000):
        assert usage(db, "test-user")["used"] == 0
        assert client.get("repository/branches").status_code == 403


def test_readiness_requires_migrations(public_client):
    assert public_client.get("/health/live").status_code == 200
    assert public_client.get("/health/ready").status_code == 503
