import pytest

from app.models import Review
from app.services.demo import sample


@pytest.mark.parametrize("left,right,expected", [
    ("[database] SQLite", "[DATABASE] Postgres", 1),
    ("[database] SQLite", "[DATABASE] sqlite.", 0),
    ("Allow network writes", "Do not allow  network writes.", 1),
    ("Use local storage", "Avoid remote storage", 0),
    ("Enable backups", "Disable backups", 1),
    ("Use SQLite", "Require SQLite", 0),
    ("Ordinary text", "More text", 0),
])
def test_conflict_groups(client, left, right, expected):
    ids = [client.post("decisions", json={"statement": s}).json()["id"] for s in [left, right]]
    checks = client.get("decisions/checks").json()
    assert len(checks["conflicts"]) == expected
    if expected:
        assert set(checks["conflicts"][0]["ids"]) == set(ids)
    client.patch("decisions/" + ids[1], json={"archived": True}).raise_for_status()
    assert not client.get("decisions/checks").json()["conflicts"]


def test_conflicts_and_retired_context_are_scoped(client, db):
    identifier = client.post("decisions", json={"statement": "Use SQLite"}).json()["id"]
    report = sample("plan", "src", 1)
    report["engineering_decisions"] = [dict(id=identifier, statement="Use SQLite", rationale="")]
    db.add(Review(id="seen", project_id="test-project", title="Earlier", report=report))
    db.commit()
    assert not client.get("decisions/checks?review_id=seen").json()["retired"]
    client.delete("decisions/" + identifier)
    assert client.get("decisions/checks?review_id=seen").json()["retired"] == [identifier]
    client.base_url = "http://testserver/api/v1/"
    pid = client.post("projects", json={"name": "Other"}).json()["id"]
    assert client.get(f"projects/{pid}/decisions/checks?review_id=seen").status_code == 404
