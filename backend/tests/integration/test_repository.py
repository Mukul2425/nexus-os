from unittest.mock import patch

import pytest

from app.services import github

META = {"id": 10, "full_name": "team/demo", "default_branch": "main"}
TOKEN = "github_pat_example_for_offline_tests"


@pytest.fixture(autouse=True)
def clean():
    github._links.clear()
    yield
    github._links.clear()


def attach(client):
    with patch.object(github, "read", return_value=META):
        r = client.put("repository", json={"repository": "team/demo", "token": TOKEN})
        assert r.status_code == 200 and TOKEN not in r.text


def test_connection_scope_and_lifecycle(client, db):
    from app.models import LoginSession, Project
    from app.api.auth import token_digest
    attach(client)
    assert client.get("repository").json()["authenticated"]
    db.add(Project(id="two", name="second", owner_id="test-user"))
    db.add(LoginSession(digest=token_digest("second"), user_id="test-user", expires_at=4102444800))
    db.commit()
    assert client.get("http://testserver/api/v1/projects/two/repository").json() is None
    assert client.get("repository", headers={"Authorization":"Bearer second"}).json() is None
    assert client.delete("repository").status_code == 204
    assert client.get("repository").json() is None
    attach(client)
    assert client.post("http://testserver/api/v1/auth/logout").status_code == 204
    assert not github._links


@pytest.mark.parametrize("name", ["team/..", "https://github.com/team/demo", "a/b?x", "x/y/z"])
def test_invalid_repository(client, name):
    assert client.put("repository", json={"repository": name}).status_code == 422


def test_connection_denied_and_expired(client):
    with patch.object(github, "read", return_value={**META,"full_name":"wrong/name"}):
        response = client.put("repository", json={"repository":"team/demo", "token":TOKEN})
        assert response.status_code == 403 and TOKEN not in response.text
    attach(client)
    with patch.object(github.time, "time", return_value=4000000000):
        assert client.get("repository").json() is None
