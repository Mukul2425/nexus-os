from unittest.mock import patch

import pytest

PROJECTS = "/api/v1/projects"


def test_private_projects(client):
    client.base_url = "http://testserver/"
    assert client.post(PROJECTS, json={"name": "  "}).status_code == 422
    assert client.post(PROJECTS, json={"name": "Other", "owner_id": "foreign"}).status_code == 422
    project = client.post(PROJECTS, json={"name": " Pilot "}).json()
    assert project["name"] == "Pilot"
    url = f"{PROJECTS}/{project['id']}"
    assert client.patch(url, json={"name": "New"}).json()["name"] == "New"
    assert len(client.get(PROJECTS).json()) == 2
    credentials = {"username": "other", "password": "a unique passphrase"}
    client.post("/api/v1/auth/register", json=credentials)
    token = client.post("/api/v1/auth/login", json=credentials).json()["access_token"]
    client.headers["Authorization"] = f"Bearer {token}"
    assert client.get(PROJECTS).json() == []
    assert client.get(url).status_code == 404
    assert client.patch(url, json={"name": "Lost"}).status_code == 404
    assert client.post(url + "/conversations").status_code == 404


@pytest.mark.parametrize("endpoint", ["/chat", "/chat/stream", "/agent/run"])
def test_foreign_conversation_rejected_before_provider(client, endpoint):
    conversation = client.post("/conversations").json()
    client.base_url = "http://testserver/"
    other = client.post(PROJECTS, json={"name": "Other"}).json()
    with patch("app.api.chat.create_llm_provider") as chat, patch("app.api.agent.get_agent_service") as agent:
        response = client.post(f"{PROJECTS}/{other['id']}{endpoint}",
                               json={**conversation, "message": "hello"})
    assert response.status_code == 404
    chat.assert_not_called()
    agent.assert_not_called()
