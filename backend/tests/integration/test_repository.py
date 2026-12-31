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
        assert client.post("repository/tree", json=PIN).json() == [{"path": "src/demo.py", "size": 4, "blob_id": ROW["sha"]}]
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
                "list_branches", "list_files", "read_files", "compare_history", "index_files"}
        data = await _call(link, "read_files", {"selection":dict(PIN, paths=["src/demo.py"])})
        assert data == {"src/demo.py":"test"}
        for paths in [[".env"], ["link.py"], ["src/demo.py"]*2]:
            with pytest.raises(github.NexusException, match="distinct"):
                await _call(link, "read_files", {"selection":dict(PIN, paths=paths)})
    with patch.object(github, "read", side_effect=remote):
        anyio.run(check)


def test_repository_review_retains_original_line_after_disconnect(client):
    import json
    attach(client)
    doc = client.post("documents", files={"document": ("plan.md", b"Build demo")}).json()
    from uuid import uuid4
    body = dict(request_key=str(uuid4()), roadmap_id=doc["document_id"], roadmap_version=1, lines=[1],
                selection=dict(PIN, paths=[ROW["path"]]))
    with patch.object(github, "read", side_effect=remote), patch("app.api.repository.create_llm_provider") as make:
        model = make.return_value
        model.generate.return_value = json.dumps({"findings": [dict(
            line=1, status="partial", evidence=[1], reason="Source", next_step="Check", acceptance="Pass")]})
        result = client.post("repository/reviews", json=body)
        assert result.status_code == 201, result.text
        assert TOKEN not in str(model.generate.call_args) and TOKEN not in result.text
        client.delete("repository")
        assert client.post("repository/reviews", json=body).json() == result.json()
        assert client.post("repository/reviews", json=dict(body, request_key=str(uuid4()))).status_code == 403
        assert model.generate.call_count == 1
        saved = client.get("reviews/" + result.json()["id"]).json()["report"]
        assert client.get("reviews/" + result.json()["id"] + "/plan").json()["nodes"][0]["line"] == 1
        assert saved["snapshot"]["blob_ids"] == {"src/demo.py": ROW["sha"]}
        assert ROW["sha"] not in str(model.generate.call_args)
        assert saved["snapshot"]["sha"] == SHA and saved["snapshot"]["branch"] == "work/one"
        evidence = saved["findings"][0]["evidence"][0]
        assert evidence["url"] == f"https://github.com/team/demo/blob/{SHA}/src/demo.py#L1"
        assert evidence["text"] == "test"


def test_github_outage_does_not_echo_token(client):
    import httpx
    with patch.object(github.httpx, "stream", side_effect=httpx.ReadTimeout(TOKEN)) as stream:
        response = client.put("repository", json={"repository": "team/demo", "token": TOKEN})
        assert stream.call_args.args == ("GET", "https://api.github.com/repos/team/demo")
        assert stream.call_args.kwargs["follow_redirects"] is False
        assert response.status_code == 502 and TOKEN not in response.text
        assert client.get("repository").json() is None


def test_delete_empty_project_forgets_credentials(client):
    attach(client)
    assert client.delete("http://testserver/api/v1/projects/test-project").status_code == 204
    assert not github._links


def test_truncated_tree_and_oversized_selection(client):
    from app.services.repository_mcp import Selection, files
    attach(client)
    with patch.object(github, "read", side_effect=[META, remote("team/demo", None, "/branches"),
                                                 {"truncated": True, "tree": []}]):
        assert client.post("repository/tree", json=PIN).status_code == 413
    link = next(iter(github._links.values()))
    with patch("app.services.repository_mcp.tree", return_value={
            "a.py": {"size": 18000}, "b.py": {"size": 18001}}):
        with pytest.raises(github.NexusException, match="36,000"):
            files(link, Selection(**PIN, paths=["a.py", "b.py"]))
