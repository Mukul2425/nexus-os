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


SHA = "a" * 40
PIN = {"repository": "team/demo", "branch": "work/one", "sha": SHA}
ROW = dict(type="blob", path="src/demo.py", sha="b"*40, size=4, mode="100644")


def remote(repo, token, suffix="", **options):
    assert repo == "team/demo"
    if not suffix:
        return META
    if suffix == "/branches":
        return [{"name": "work/one", "commit": {"sha": SHA}}]
    if suffix == "/git/trees/" + SHA:
        return {"truncated": False, "tree": [ROW, dict(ROW, mode="120000", path="link.py"),
                dict(ROW, path=".env"), dict(ROW, path="credentials.txt")]}
    assert suffix == "/git/blobs/" + ROW["sha"]
    return dict(sha=ROW["sha"], encoding="base64", content="dGVzdA==")


def test_mcp_pins_and_filters(client):
    attach(client)
    with patch.object(github, "read", side_effect=remote):
        r = client.get("repository/branches")
        assert r.json() == [{"name": "work/one", "sha": SHA}]
        assert client.post("repository/tree", json=PIN).json() == [{"path": "src/demo.py", "size": 4}]
        assert client.post("repository/tree", json=dict(PIN, sha="c"*40)).status_code == 409
        assert client.post("repository/tree", json=dict(PIN, repository="else/where")).status_code == 409


def test_revoke_stops_mcp(client):
    attach(client)
    with patch.object(github, "read", return_value=dict(META, id=15)) as read:
        assert client.get("repository/branches").status_code == 403
        assert client.get("repository").json() is None
        assert read.call_count == 1


def test_mcp_read_only_and_bounded():
    import anyio
    from mcp.shared.memory import create_connected_server_and_client_session
    from app.services.repository_mcp import server, _call
    link = github.Connection("team/demo", 10, "main", 0, None)

    async def check():
        async with create_connected_server_and_client_session(server(link)) as session:
            assert {tool.name for tool in (await session.list_tools()).tools} == {
                "list_branches", "list_files", "read_files"}
        data = await _call(link, "read_files", {"selection":dict(PIN, paths=["src/demo.py"])})
        assert data == {"src/demo.py":"test"}
        for paths in [[".env"], ["link.py"], ["src/demo.py"]*2]:
            with pytest.raises(github.NexusException, match="distinct"):
                await _call(link, "read_files", {"selection":dict(PIN, paths=paths)})
    with patch.object(github, "read", side_effect=remote):
        anyio.run(check)
