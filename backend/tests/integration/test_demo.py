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
