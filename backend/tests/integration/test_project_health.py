from datetime import datetime, timedelta

from app.models import Review
from app.services.demo import sample
from app.services.health import summarize


def stored(db, version, date):
    row = Review(project_id="test-project", report=sample("plan", "code", version),
                 title="Sample", created_at=date)
    db.add(row)
    db.commit()
    return row


def test_health_is_scoped_and_does_not_poll(client, db):
    now = datetime(2026, 1, 15)
    row = stored(db, 2, now - timedelta(days=7))
    health, ready = summarize(db, row, {"changes":[]}, now)
    assert health["ready"] == health["waiting"] == 1 and health["blocked"] == 0
    assert health["age_days"] == 7 and "Review is at least seven days old" in health["signals"]
    assert ready[0]["line"] == 4
    for text in ["Enable sync", "Disable sync"]:
        client.post("decisions", json={"statement":text}).raise_for_status()
    result = client.get("reviews/progress").json()["health"]
    assert result["status"] == "Needs attention"
    assert "Potential decision conflicts · 1" in result["signals"]
    assert "Enable sync" not in str(result)
    client.base_url = "http://testserver/api/v1/"
    assert client.get("auth/usage").json()["used"] == 0
    other = client.post("projects", json={"name":"Other"}).json()["id"]
    assert client.get(f"projects/{other}/reviews/progress").json() is None


def test_health_reports_blocking_and_partial_coverage(client, db):
    row = stored(db, 2, datetime(2026, 1, 1))
    data = row.report
    data["findings"][3]["decision"] = "dismissed"
    data["analysis"]["total"] = 7
    data["findings"][2]["status"] = "unknown"
    from sqlalchemy.orm.attributes import flag_modified
    flag_modified(row, "report")
    db.commit()
    result = client.get("reviews/progress").json()["health"]
    assert result["outside"] == 3 and result["evidence"] == 1
    assert result["blocked"] == 1 and not result["ready"]


def test_weekly_window_baseline_and_privacy(client, db):
    from app.services.weekly import weekly
    now = datetime(2026, 3, 2)
    start = now - timedelta(days=7)
    client.get("reviews/progress").raise_for_status()
    db.info["project_id"] = "test-project"
    stored(db, 2, start - timedelta(days=2))
    earlier = stored(db, 1, start - timedelta(seconds=1))
    earlier.report = {**earlier.report, "findings": [dict(r, note="private-note")
                      for r in earlier.report["findings"]]}
    db.commit()
    assert weekly(db, now)["count"] == 0
    stored(db, 2, start)
    other = stored(db, 1, now - timedelta(days=1))
    other.report = sample("plan", "unrelated", 1)
    db.commit()
    stored(db, 2, now)
    stored(db, 1, now + timedelta(seconds=1))
    result = weekly(db, now)
    assert result["count"] == 3 and result["matched"] == 2
    assert result["baseline"]["created_at"] == earlier.created_at
    assert result["totals"] == {"completed": 1, "improved": 1, "unchanged": 2}
    assert result["actions"][0]["line"] == 4
    for value in ("write_gpx", "private-note", "evidence", "previous_decision"):
        assert value not in str(result["changes"])
    assert "private-note" not in str(result) and "write_gpx" not in str(result)


def test_weekly_handles_first_review_equal_dates_and_project_isolation(client, db):
    from app.services.health import utcnow
    assert client.get("reviews/weekly").json()["count"] == 0
    now = utcnow()
    stored(db, 1, now)
    assert client.get("reviews/weekly").json()["baseline"] is None
    stored(db, 2, now)
    data = client.get("reviews/weekly").json()
    assert data["baseline"]["revision"] == "v1" and data["current"]["revision"] == "v2"
    assert data["health"]["sample"]
    client.base_url = "http://testserver/api/v1/"
    other = client.post("projects", json={"name":"Separate"}).json()["id"]
    assert client.get(f"projects/{other}/reviews/weekly").json()["count"] == 0
    assert client.get("auth/usage").json()["used"] == 0
