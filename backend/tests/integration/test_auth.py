from sqlalchemy import select

from app.api.auth import token_digest
from app.models import LoginSession, User

AUTH = "/api/v1/auth"
LOGIN = {"username": "TestUser", "password": "my long test passphrase"}


def test_account_lifecycle(public_client, db):
    client = public_client
    assert client.get(AUTH + "/me").status_code == 401
    profile = client.post(AUTH + "/register", json=LOGIN)
    assert profile.status_code == 201
    assert set(profile.json()) == {"id", "username"}
    assert profile.json()["username"] == "testuser"
    assert db.scalar(select(User).where(User.username == "testuser")).password_hash.startswith("$argon2id$")
    assert client.post(AUTH + "/register", json=LOGIN).status_code == 409
    assert client.post(AUTH + "/login", json={**LOGIN, "password": "incorrect password"}).status_code == 401
    login = client.post(AUTH + "/login", json=LOGIN)
    assert login.headers["cache-control"] == "no-store"
    token = login.json()["access_token"]
    assert db.get(LoginSession, token_digest(token))
    assert not db.get(LoginSession, token)
    client.headers["Authorization"] = f"Bearer {token}"
    assert client.get(AUTH + "/me").json() == profile.json()
    assert client.post(AUTH + "/logout").status_code == 204
    assert client.get(AUTH + "/me").status_code == 401


def test_password_is_never_echoed(public_client):
    result = public_client.post(AUTH + "/register", json={**LOGIN, "password": "shortsecret"})
    assert result.status_code == 422
    assert "shortsecret" not in result.text


def test_session_expiry(client, db):
    session = db.get(LoginSession, token_digest("test-token"))
    session.expires_at = 1
    db.commit()
    assert client.get("/memories").status_code == 401


def test_throttled(public_client):
    for _ in range(15):
        assert public_client.post(AUTH + "/login", json={}).status_code == 422
    assert public_client.post(AUTH + "/login", json={}).status_code == 429
