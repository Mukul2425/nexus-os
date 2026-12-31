"""Counterfactual input checks with a deterministic provider. No model grading."""
import json
from unittest.mock import patch

import pytest


@pytest.mark.parametrize("decision", [
    "Keep GitHub access read only", "Keep uploads local", "Use SQLite for the pilot",
    "Support offline exports", "Require explicit confirmation", "Store timestamps in UTC",
    "Restrict registration to invitees", "Use server-side sessions", "Keep a single API worker",
    "Cap external requests per hour",
])
def test_context_pair(client, decision):
    def source(name, text):
        return client.post("documents", files={"document": (name, text)}).json()["document_id"]

    base = dict(roadmap_id=source("plan.md", "Prepare pilot\nCheck deployment"), roadmap_version=1,
                snapshot_id=source("pilot.txt", "def prepare(): pass"), snapshot_version=1, lines=[1])
    did = client.post("decisions", json={"statement": decision}).json()["id"]
    mid = client.post("memories", json={"content": "Small pilot"}).json()["id"]
    client.post("decisions", json={"statement": "Unrelated decision"})
    requests = []

    def generate(messages, **kwargs):
        data = json.loads(messages[-1].content)
        requests.append(data)
        assert "Unrelated decision" not in messages[-1].content
        step = data.get("engineering_decisions", [{"statement": "Start pilot"}])[0]["statement"]
        return json.dumps({"findings": [dict(line=int(next(iter(data["roadmap"]))),
            status="partial", evidence=[1], reason="Stub", next_step=step, acceptance="Verify") ]})

    with patch("app.api.reviews.create_llm_provider") as make:
        make.return_value.generate.side_effect = generate
        before = client.post("reviews", json=base).json()["id"]
        client.post("reviews", json=dict(base, lines=[2])).raise_for_status()
        after = client.post("reviews", json=dict(base, decision_ids=[did], memory_ids=[mid])).json()
    assert requests[0]["decisions"] == [] and "engineering_decisions" not in requests[0]
    assert requests[-1]["engineering_decisions"] == [{"statement": decision, "rationale": ""}]
    assert requests[-1]["decisions"] == ["Small pilot"]
    path = "reviews/" + after["id"] + "/pilot"
    assert client.get(path + "/baseline").json() == {"id": before, "steps": {"1": "Start pilot"}}
    data = {"rating": "mixed", "context": {"decision-" + did: "helpful", "memory-0": "ignored"}}
    assert client.put(path, json=data).status_code == 200
    for key in ("memory-1", "decision-unselected"):
        assert client.put(path, json=dict(data, context={key: "ignored"})).status_code == 422
    client.delete("reviews/" + before)
    assert client.get(path + "/baseline").json() is None
    assert client.get(path).json()["context"] == data["context"]
