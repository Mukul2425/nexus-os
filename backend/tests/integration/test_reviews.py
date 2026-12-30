import json
from unittest.mock import patch

import pytest


def inputs(client):
    def upload(name, content):
        return client.post("/documents", files={"document": (name, content)}).json()["document_id"]

    return dict(roadmap_id=upload("plan.md", b"Login\nArchive"), roadmap_version=1,
                snapshot_id=upload("code.txt", b"def login():\n    pass"), snapshot_version=1,
                lines=[1], memory_ids=[client.post("/memories", json={"content": "Use SSO"}).json()["id"]])


def finding(**fields):
    return {"line": 1, "status": "partial", "evidence": [1], "reason": "Stub",
            "next_step": "Implement login", "acceptance": "Test a login", **fields}


def test_review_uses_exact_lines_and_saves_decisions(client):
    data = inputs(client)
    with patch("app.api.reviews.create_llm_provider") as make:
        model = make.return_value
        model.generate.return_value = json.dumps({"findings": [finding()]})
        result = client.post("/reviews", json=data)
        assert result.status_code == 201
        assert "Use SSO" in model.generate.call_args.args[0][-1].content
        assert result.json()["report"]["findings"][0]["evidence"][0]["text"] == "def login():"
        review_id = result.json()["id"]
        assert client.get("/reviews").json()[0]["id"] == review_id
        url = "/reviews/" + review_id
        update = {"line": 1, "decision": "accepted", "note": "Yes"}
        assert client.patch(url, json=update).status_code == 200
        assert client.get(url).json()["report"]["findings"][0]["note"] == "Yes"
        client.base_url = "http://testserver/api/v1/"
        pid = client.post("projects", json={"name": "Other"}).json()["id"]
        other = "projects/" + pid
        assert client.post(other + "/reviews", json=data).status_code == 404
        assert client.get(other + url).status_code == 404
        assert client.patch(other + url, json=update).status_code == 404
        assert client.delete(other + url).status_code == 404
        model.generate.assert_called_once()
        assert client.delete("projects/test-project" + url).status_code == 204


@pytest.mark.parametrize("rows", [[], [finding(evidence=[8])], [finding(evidence=[])],
                                  [finding(line=2)], [finding(), finding()]])
def test_unverifiable_review_is_not_persisted(client, rows):
    data = inputs(client)
    with patch("app.api.reviews.create_llm_provider") as make:
        make.return_value.generate.return_value = json.dumps({"findings": rows})
        assert client.post("/reviews", json=data).status_code == 502
        assert client.get("/reviews").json() == []


def test_stale_version_fails_before_generation(client):
    data = inputs(client)
    with patch("app.api.reviews.create_llm_provider") as make:
        assert client.post("/reviews", json={**data, "snapshot_version": 2}).status_code == 409
        make.return_value.generate.assert_not_called()


@pytest.mark.parametrize("evidence", [[], [1]])
def test_missing_requires_explicit_negative_evidence(client, evidence):
    data = inputs(client)
    with patch("app.api.reviews.create_llm_provider") as make:
        make.return_value.generate.return_value = json.dumps({"findings": [finding(status="missing", evidence=evidence)]})
        result = client.post("/reviews", json=data).json()["report"]["findings"][0]
    assert result["status"] == "unknown"
    assert not result["evidence"]


def test_lost_response_reuses_report_without_new_charge(client, db):
    from uuid import uuid4
    from app.services.budget import usage
    data = dict(inputs(client), request_key=str(uuid4()))
    with patch("app.api.reviews.create_llm_provider") as make:
        model = make.return_value
        model.generate.side_effect = ['{}', json.dumps({"findings": [finding()]})]
        initial = client.post("reviews", json=data)
        assert initial.status_code == 201
        used = usage(db,"test-user")["used"]
        assert client.post("reviews", json=data).json() == initial.json()
        assert client.post("reviews", json=dict(data, lines=[2])).status_code == 409
        assert usage(db,"test-user")["used"] == used
        assert model.generate.call_count == 2
        assert len(client.get("reviews").json()) == 1


def test_invalid_response_stops_after_single_retry(client):
    data = inputs(client)
    with patch("app.api.reviews.create_llm_provider") as make:
        make.return_value.generate.return_value = "{}"
        assert client.post("reviews", json=data).status_code == 502
        assert make.return_value.generate.call_count == 2
        assert client.get("reviews").json() == []
