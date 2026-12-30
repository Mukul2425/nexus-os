import pytest


@pytest.fixture
def demo(client):
    client.base_url = "http://testserver/api/v1/"
    root = "projects/" + client.post("projects/demo").json()["id"] + "/reviews/"
    return root + client.get(root).json()[0]["id"]


def test_private_observation_lifecycle(client, demo):
    path = demo + "/pilot"
    assert client.get(path).json() is None
    data = {"rating": "mixed", "note": "private field notes", "evidence": {}, "context": {},
            "usual_minutes": None, "nexus_minutes": None, "acted": False}
    assert client.put(path, json=data).json() == data
    assert client.get(path).json() == data
    history = client.get(demo.rsplit("/", 1)[0])
    assert history.json()[0]["evaluated"] is True
    assert data["note"] not in history.text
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


def test_checks_only_cited_findings(client, demo, db):
    from app.models import Review
    path = demo + "/pilot"
    data = {"rating": "mixed", "evidence": {"1": "supported", "2": "contradicted"}}
    assert client.put(path, json=data).status_code == 200
    assert client.get(path).json()["evidence"] == data["evidence"]
    assert client.get(demo).json()["report"]["findings"][0]["decision"] == "pending"
    review = db.get(Review, demo.split("/")[-1])
    report = review.report
    review.report = {**report, "findings": [*report["findings"][:-1],
                      {**report["findings"][-1], "evidence": []}]}
    db.commit()
    for invalid in [{"4": "supported"}, {"99": "supported"}, {"2": "invented"}]:
        assert client.put(path, json=dict(data, evidence=invalid)).status_code == 422
    assert client.get(path).json()["evidence"] == data["evidence"]


def test_pilot_data_omitted_from_follow_up(client, demo):
    import json
    from unittest.mock import patch

    client.put(demo + "/pilot", json={"rating": "mixed", "note": "Confidential observation"})
    with patch("app.api.reviews.create_llm_provider") as make:
        generate = make.return_value.generate
        generate.return_value = json.dumps({"answer": "Check the citation.", "lines": [1]})
        response = client.post(demo + "/discussion", json={"question": "What changed?"})
        assert response.status_code == 201
        assert "Confidential observation" not in str(generate.call_args)
