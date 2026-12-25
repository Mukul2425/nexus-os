import pytest

from app.models import Review
from app.services.continuity import compare, key


def report(*items, branch="main", sha="a", paths=None, roadmap="plan"):
    return dict(roadmap={"id": roadmap, "name": "plan.md", "version": 1},
                snapshot=dict(repository="team/example", name="team/example", branch=branch,
                              sha=sha * 40, paths=paths or ["src/a.py"]),
                decisions=[], findings=[
                    dict(milestone=text, line=n, status=status, reason="test", evidence=[],
                         next_step="Check " + text, acceptance="Verify " + text,
                         decision="pending", note="") for n, (text, status) in enumerate(items, 1)])


def save(db, data, project="test-project"):
    review = Review(project_id=project, title="Demo", report=data)
    db.add(review)
    db.commit()
    return review.id


def test_compare_line_moves_and_tags(client, db):
    first = save(db, report(("- [NX-1] Login", "partial"), ("2. Search", "missing")))
    save(db, report(("Other", "partial"), branch="other"))
    latest = save(db, report(("- [x] Search", "partial"), ("[NX-1] Sign in", "implemented"), sha="b"))
    result = client.get(f"reviews/{latest}/comparison").json()
    assert result["baseline"]["id"] == first
    assert [row["previous_line"] for row in result["changes"]] == [2, 1]
    assert result["current"]["revision"] == "b" * 40
    assert client.get(f"reviews/{first}/comparison?baseline={latest}").status_code == 404


def test_ambiguous_or_renamed_is_not_assumed_equal():
    before = report(("A", "implemented"), ("A", "partial"), ("B", "partial"))
    after = report(("a", "missing"), ("C", "partial"), paths=["different.py"])
    result = compare(before, after)
    assert result["files_changed"]
    assert result["changes"][0]["ambiguous"]
    assert [row["before"] for row in result["changes"]] == [None, None, "partial"]
    assert key("[NX-1] New title") == key("- [ ] [nx-1] Old title")


@pytest.mark.parametrize("other", [{"branch": "elsewhere"}, {"roadmap": "other"}])
def test_no_incompatible_baseline(client, db, other):
    first = save(db, report(("A", "partial"), **other))
    latest = save(db, report(("A", "implemented")))
    assert client.get(f"reviews/{latest}/comparison").json()["baseline"] is None
    assert client.get(f"reviews/{latest}/comparison?baseline={first}").status_code == 404


def test_cross_project_baseline_hidden(client, db):
    from app.models import Project
    db.add(Project(id="other", owner_id="test-user", name="Other"))
    db.commit()
    foreign = save(db, report(("private", "implemented")), "other")
    current = save(db, report(("item", "unknown")))
    assert client.get(f"reviews/{foreign}/comparison").status_code == 404
    assert client.get(f"reviews/{current}/comparison?baseline={foreign}").status_code == 404
    assert "private" not in client.get(f"reviews/{current}/comparison").text


@pytest.mark.parametrize("prior,now,expected", [
    ("implemented", "missing", "possible regression"),
    ("implemented", "partial", "possible regression"),
    ("missing", "partial", "improved"),
    ("partial", "implemented", "completed"),
    ("partial", "unknown", "evidence lost"),
    ("unknown", "implemented", "evidence added"),
    ("unknown", "unknown", "unchanged"),
])
def test_track_status(prior, now, expected):
    result = compare(report(("A", prior)), report(("A", now), sha="b"))
    assert result["totals"] == {expected: 1}


def test_no_regression_from_coverage_or_reassessment():
    old = report(("A", "implemented"), ("B", "implemented"))
    new = report(("A", "partial"), ("C", "partial"))
    assert compare(old, new)["totals"] == {"reassessed": 1, "newly reviewed": 1, "not reviewed": 1}
    new["snapshot"]["paths"] = ["src/b.py"]
    assert compare(old, new)["changes"][0]["kind"] == "scope changed"


def test_document_revisions_can_be_compared(client, db):
    for version in [1, 2, 3]:
        data = report(("Demo", "partial" if version == 1 else "implemented"))
        data["snapshot"] = dict(id="doc", name="demo.txt", version=version)
        current = save(db, data)
        if version == 1:
            first = current
    result = client.get(f"reviews/{current}/comparison?baseline={first}").json()
    assert result["baseline"]["revision"] == "v1"
    assert result["totals"]["completed"] == 1


def test_selected_decision_snapshot_and_archive(client):
    import json
    from unittest.mock import patch

    created = client.post("decisions", json={"statement": "Read only", "rationale": "Pilot"})
    assert created.status_code == 201
    decision_id = created.json()["id"]
    client.post("decisions", json={"statement": "unselected"})
    def upload(name):
        return client.post("documents", files={"document": (name, b"test")}).json()["document_id"]

    request = dict(roadmap_id=upload("plan.md"), snapshot_id=upload("src.txt"),
                   snapshot_version=1, roadmap_version=1, lines=[1], decision_ids=[decision_id])
    with patch("app.api.reviews.create_llm_provider") as make:
        model = make.return_value
        model.generate.return_value = json.dumps({"findings":[dict(line=1, status="partial",
            evidence=[1], reason="Check", next_step="Review", acceptance="test")]})
        saved = client.post("reviews", json=request).json()
        payload = str(model.generate.call_args)
        assert "Read only" in payload and "unselected" not in payload
        url = "decisions/" + decision_id
        assert client.patch(url, json={"archived": True}).status_code == 200
        assert client.post("reviews", json=request).status_code == 404
        assert model.generate.call_count == 1
        assert client.delete(url).status_code == 204
        stored = client.get("reviews/" + saved["id"]).json()
        assert stored["report"]["engineering_decisions"][0]["rationale"] == "Pilot"


def test_decisions_stay_private(client):
    record = client.post("decisions", json={"statement":"Private"}).json()
    client.base_url = "http://testserver/api/v1/"
    other = client.post("projects", json={"name":"Other"}).json()["id"]
    path = "projects/" + other + "/decisions"
    assert client.get(path).json() == []
    assert client.delete(path + "/" + record["id"]).status_code == 404
    assert client.patch(path + "/" + record["id"], json={"archived":True}).status_code == 404
    assert client.delete("projects/test-project").status_code == 409


def test_discussion_scope_history_and_delete(client, db):
    from unittest.mock import patch
    from app.models import Project
    from app.models.workspace import ReviewTurn
    db.add(Project(id="other", owner_id="test-user", name="Other"))
    db.commit()
    foreign = save(db, report(("Secret", "unknown")), "other")
    review = save(db, report(("Local", "implemented")))
    url = f"reviews/{review}/discussion"
    with patch("app.api.reviews.create_llm_provider") as make:
        assert client.post(f"reviews/{foreign}/discussion", json={"question":"test"}).status_code == 404
        assert client.get(f"reviews/{foreign}/discussion").status_code == 404
        make.assert_not_called()
        model = make.return_value
        model.generate.return_value = '{"answer":"Inspect evidence", "lines":[1,1]}'
        for i in range(6):
            result = client.post(url, json={"question": f"Question {i}"})
            assert result.status_code == 201 and result.json()["lines"] == [1]
        messages = str(model.generate.call_args)
        assert "Secret" not in messages and "Question 0" not in messages
        assert "Question 1" in messages and "Local" in messages
        assert len(client.get(url).json()) == 6
        model.generate.return_value = '{"answer":"Invalid", "lines":[99]}'
        assert client.post(url, json={"question":"retry"}).status_code == 502
        assert len(client.get(url).json()) == 6
        assert client.delete(f"reviews/{review}").status_code == 204
        assert db.query(ReviewTurn).count() == 0


def test_follow_up_budget(client, db, monkeypatch):
    from app.core.config import settings
    from unittest.mock import patch
    monkeypatch.setattr(settings, "HOURLY_OPERATIONS", 1)
    url = "reviews/" + save(db, report(("A","partial"))) + "/discussion"
    with patch("app.api.reviews.create_llm_provider") as make:
        make.return_value.generate.return_value = '{"answer":"Unclear","lines":[]}'
        assert client.post(url,json={"question":"Why?"}).status_code == 201
        assert client.post(url,json={"question":"Again?"}).status_code == 429
        assert client.get(url).status_code == 200
        assert make.call_count == 1


def test_prioritize_accepted_and_regression_before_open_items(client, db):
    save(db, report(("A","partial"), ("B","implemented"), ("C","unknown")))
    new = report(("A","partial"), ("B","partial"), ("C","unknown"), ("D","missing"),
                 ("E","missing"), ("F","implemented"), sha="b")
    new["findings"][2]["decision"] = "accepted"
    new["findings"][4]["decision"] = "dismissed"
    new["findings"][5]["decision"] = "accepted"
    current = save(db, new)
    path = f"reviews/{current}"
    actions = client.get(path + "/comparison").json()["actions"]
    assert [a["milestone"] for a in actions] == ["C", "B", "D"]
    client.patch(path, json={"line":3, "decision":"dismissed", "note":"Later"})
    actions = client.get(path + "/comparison").json()["actions"]
    assert [a["milestone"] for a in actions] == ["B", "D", "A"]


def test_dashboard_scope_and_counts(client, db):
    assert client.get("reviews/progress").json() is None
    for _ in range(7):
        save(db, report(("Login", "implemented"), ("Storage","partial")))
    save(db, report(("Other", "missing"),branch="dev"))
    latest = save(db, report(("Login", "partial"), ("Storage","implemented"), ("MCP","unknown"),sha="b"))
    client.post("decisions", json={"statement":"No writes"})
    data = client.get("reviews/progress").json()
    assert len(data["trend"]) == 6 and data["trend"][0]["id"] == latest
    assert all(d["total"] == 2 for d in data["trend"][1:])
    assert data["decisions"] == 1
    assert data["totals"] == {"possible regression":1,"completed":1,"newly reviewed":1}
    assert data["trend"][0]["counts"] == {"partial":1,"implemented":1,"unknown":1}
    assert data["actions"][0]["milestone"] == "Login"
