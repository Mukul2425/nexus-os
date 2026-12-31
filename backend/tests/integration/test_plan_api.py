import json
from unittest.mock import patch

from app.models import Review


def test_plan_coverage_survives_source_deletion(client):
    def upload(name, text):
        return client.post("documents", files={"document": (name, text)}).json()["document_id"]
    roadmap = upload("plan.md", "[API] Serve [depends: DB]\n\n[DB] Hidden detail\nCall API")
    source = upload("code.txt", "def api(): pass")
    data = dict(roadmap_id=roadmap, roadmap_version=1, snapshot_id=source, snapshot_version=1, lines=[1])
    with patch("app.api.reviews.create_llm_provider") as make:
        generate = make.return_value.generate
        generate.return_value = json.dumps({"findings": [dict(line=1, status="unknown", evidence=[],
            reason="No evidence", next_step="Find source", acceptance="Run test")]})
        saved = client.post("reviews", json=data).json()
        assert "Hidden detail" not in str(generate.call_args) and "Hidden detail" not in str(saved)
        client.delete("documents/" + roadmap).raise_for_status()
        url = "reviews/" + saved["id"] + "/plan"
        result = client.get(url).json()
        assert result["skipped"] == [3, 4] and result["total"] == 3
        assert {gap["kind"] for gap in result["gaps"]} == {"Evidence", "Dependency"}
        assert generate.call_count == 1
        client.base_url = "http://testserver/api/v1/"
        other = client.post("projects", json={"name": "Other"}).json()["id"]
        assert client.get("projects/" + other + "/" + url).status_code == 404


def test_old_reviews_do_not_claim_full_coverage(client, db):
    from app.services.demo import sample
    report = sample("r", "s", 1)
    del report["analysis"]
    db.add(Review(id="old", project_id="test-project", title="Legacy", report=report))
    db.commit()
    plan = client.get("reviews/old/plan").json()
    assert plan["total"] is None and plan["skipped"] == []
