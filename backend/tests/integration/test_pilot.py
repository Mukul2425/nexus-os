import pytest


@pytest.fixture
def demo(client):
    client.base_url = "http://testserver/api/v1/"
    root = "projects/" + client.post("projects/demo").json()["id"] + "/reviews/"
    return root + client.get(root).json()[0]["id"]


def test_private_observation_lifecycle(client, demo):
    path = demo + "/pilot"
    assert client.get(path).json() is None
    data = {"rating": "mixed", "note": "private field notes"}
    assert client.put(path, json=data).json() == data
    assert client.get(path).json() == data
    assert data["note"] not in client.get(demo).text
    assert client.put(path, json={"rating": "helpful"}).json()["note"] == ""
    for bad in [dict(data, rating="bad"), dict(data, note="a" * 1001), dict(data, extra=True)]:
        assert client.put(path, json=bad).status_code == 422
    foreign = "projects/test-project/reviews/" + path.split("/")[-2] + "/pilot"
    for method in ("get", "put", "delete"):
        assert client.request(method, foreign, json=data).status_code == 404
    assert client.delete(path).status_code == 204
    assert client.get(path).json() is None
    assert client.get("auth/usage").json()["used"] == 0
    client.put(path, json=data)
    assert client.delete(demo).status_code == 204
    assert client.get(path).status_code == 404
