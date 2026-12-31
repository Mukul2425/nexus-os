from datetime import datetime, timedelta

import pytest

from app.models import Review


@pytest.mark.parametrize("days,returned", [(0, False), (1, True), (14, True), (15, False)])
def test_metrics_and_redaction(client, db, days, returned):
    now = datetime(2026, 1, 1)
    for i, delta in enumerate([0, days]):
        db.add(Review(project_id="test-project", id=f"review-key-{i}", title="secret title",
                      report={"findings": [{"line": 1, "evidence": [{"text": "secret code"}]}],
                              "decisions": ["private memory"]}, created_at=now + timedelta(days=delta)))
    db.commit()
    assert client.get("reviews/pilot-summary").json()["median_saved_pct"] is None
    path = "reviews/review-key-0/pilot"
    data = dict(rating="helpful", note="private note", acted=True, usual_minutes=20,
                nexus_minutes=10, context={"memory-0": "helpful"}, evidence={"1": "supported"})
    for bad in [dict(usual_minutes=0), dict(nexus_minutes=None), dict(nexus_minutes=True),
                dict(usual_minutes=1441)]:
        assert client.put(path, json={**data, **bad}).status_code == 422
    assert client.put(path, json=data).status_code == 200
    assert client.put("reviews/review-key-1/pilot", json=dict(data, nexus_minutes=24)).status_code == 200
    out = client.get("reviews/pilot-summary")
    assert all(text not in out.text for text in ["secret", "private", "review-key", "test-project", "memory-0"])
    summary = out.json()
    assert summary["pairs"] == 2 and summary["median_saved_pct"] == 15
    assert summary["later_review_with_action_14d"] == returned
    assert summary["evidence"] == {"supported": 2}
    assert summary["memories"] == {"helpful": 2}
    assert client.delete(path).status_code == 204
    assert client.get("reviews/pilot-summary").json()["median_saved_pct"] == -20
    client.base_url = "http://testserver/api/v1/"
    demo = "projects/" + client.post("projects/demo").json()["id"] + "/reviews/"
    rid = client.get(demo).json()[0]["id"]
    assert client.put(demo + rid + "/pilot", json={"rating": "mixed"}).status_code == 200
    summary = client.get(demo + "pilot-summary").json()
    assert summary["excluded_samples"] == 2 and summary["reviews"] == summary["evaluations"] == 0
