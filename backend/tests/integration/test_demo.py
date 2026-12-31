def test_demo_is_private_and_reopens_without_usage(client):
    client.base_url = "http://testserver/api/v1/"
    demo = client.post("projects/demo").json()
    assert demo["demo"]
    assert client.post("projects/demo").json()["id"] == demo["id"]
    root = "projects/" + demo["id"]
    assert len(client.get(root + "/reviews").json()) == 2
    progress = client.get(root + "/reviews/progress").json()
    assert progress["totals"]["completed"] == 1
    assert progress["totals"]["improved"] == 1
    assert client.get("auth/usage").json()["used"] == 0
    assert client.get("projects/test-project/reviews").json() == []
    creds = {
        "username": "visitor", "password": "Another example password 123"
    }
    assert client.post("auth/register", json=creds).status_code == 201
    token = client.post("auth/login", json=creds).json()["access_token"]
    client.headers["Authorization"] = "Bearer " + token
    assert client.get(root).status_code == 404
    assert client.post("projects/demo").json()["id"] != demo["id"]


def test_demo_mode_blocks_provider_routes_before_reserving(client, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "DEMO_ONLY", True)
    for method, path in [("POST", "chat"), ("POST", "chat/stream"), ("POST", "documents"),
                         ("POST", "memories"), ("POST", "agent/run"), ("PUT", "repository"),
                         ("GET", "repository/branches"), ("POST", "repository/tree"),
                         ("POST", "reviews/example/discussion")]:
        response = client.request(method, path)
        assert response.status_code == 403, path
    client.base_url = "http://testserver/api/v1/"
    root = "projects/" + client.post("projects/demo").json()["id"]
    assert client.get(root + "/reviews/progress").status_code == 200
    assert client.get("auth/usage").json()["used"] == 0


def test_demo_mode_blocks_review_generation(client, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "DEMO_ONLY", True)
    plan = dict(roadmap_id="roadmap", roadmap_version=1, lines=[1])
    assert client.post("reviews", json=dict(plan, snapshot_id="code", snapshot_version=1)).status_code == 403
    selection = dict(repository="team/repo", branch="main", sha="a" * 40, paths=["app.py"])
    assert client.post("repository/reviews", json=dict(plan, selection=selection)).status_code == 403
