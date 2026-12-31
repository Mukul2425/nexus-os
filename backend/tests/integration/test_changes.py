from unittest.mock import patch

import pytest

from app.models import Review
from app.services import github
from app.services.changes import impact
from app.services.demo import sample

BASE, HEAD = "a" * 40, "c" * 40
META = {"id": 1, "full_name": "team/demo", "default_branch": "main"}


def report():
    data = sample("plan", "src", 2)
    data.pop("sample")
    data["snapshot"] = dict(repository="team/demo", name="team/demo", branch="main", sha=BASE,
                            paths=["a.py", "b.py"], blob_ids={"a.py": "b"*40, "b.py": "d"*40})
    for row in data["findings"]:
        row["evidence"][0]["path"] = "b.py" if row["line"] == 4 else "a.py"
    return data


def remote(repo, token, suffix="", **kwargs):
    assert repo == "team/demo"
    if not suffix:
        return META
    if suffix == "/branches":
        return [dict(name="main", commit={"sha": HEAD})]
    if suffix == "/git/trees/" + HEAD:
        return dict(truncated=False, tree=[dict(type="blob", path=p, mode="100644", size=4, sha=s*40)
                                          for p, s in [("a.py", "b"), ("b.py", "e")]])
    raise AssertionError(suffix)


@pytest.fixture
def connected(client, db):
    db.add(Review(id="saved", project_id="test-project", title="Earlier", report=report()))
    db.commit()
    with patch.object(github, "read", side_effect=remote):
        client.put("repository", json={"repository": "team/demo"}).raise_for_status()
        yield client
    client.delete("repository")


def test_changes_trace_prerequisites_without_blob_or_model(connected):
    response = connected.post("repository/changes", json={"review_id": "saved"})
    assert response.status_code == 200
    delta = response.json()
    assert [f["status"] for f in delta["files"]] == ["unchanged", "changed"]
    assert [r["line"] for r in delta["affected"]] == [3, 4]
    assert delta["fits"] and delta["pin"]["sha"] == HEAD
    assert connected.post("repository/changes", json={"review_id": "absent"}).status_code == 404
    connected.delete("repository")
    assert connected.post("repository/changes", json={"review_id": "saved"}).status_code == 403


def test_imports_and_unknowns():
    data = report()
    data["analysis"]["imports"] = [dict(source="a.py", target="b.py"), dict(source="b.py", target="a.py")]
    assert len(impact(data, {"b.py"})) == 4
    data["analysis"]["imports"] = []
    data["findings"][0]["evidence"] = []
    assert len(impact(data, {"b.py"})) == 3
    assert impact(data, set()) == []


def test_unchanged_skips_tree(connected, db):
    saved = db.get(Review, "saved")
    saved.report = {**saved.report, "snapshot": dict(saved.report["snapshot"], sha=HEAD)}
    db.commit()
    with patch.object(github, "read", side_effect=remote) as read:
        assert not connected.post("repository/changes", json={"review_id":"saved"}).json()["affected"]
        assert len(read.call_args_list) == 2

def test_commit_summary_redacts_patch_and_validates_revision(connected):
    def compare(repo, token, suffix="", **kwargs):
        if suffix == "/compare/" + BASE + "..." + HEAD:
            assert kwargs == {"page": 1, "per_page": 10}
            return dict(status="diverged", ahead_by=14, behind_by=2,
                        files=[{"patch":"Private patch"}], commits=[
                            dict(sha=f"{i:040x}", commit=dict(message="Title\nPrivate body"))
                            for i in range(14)])
        return remote(repo, token, suffix, **kwargs)

    data = dict(review_id="saved", sha=HEAD)
    with patch.object(github, "read", side_effect=compare):
        result = connected.post("repository/commits", json=data)
        assert result.status_code == 200
        assert len(result.json()["commits"]) == 10 and result.json()["ahead"] == 14
        assert "Private" not in result.text
        assert connected.post("repository/commits", json=dict(data, sha=BASE)).status_code == 409
        assert connected.post("repository/commits", json=dict(data, sha="bad")).status_code == 422
        assert connected.post("repository/commits", json=dict(data, base=HEAD)).status_code == 422

def test_reassessment_rechecks_pin_scope_and_replays(connected, db):
    import json
    from uuid import uuid4
    from app.services.budget import usage
    delta = connected.post("repository/changes", json={"review_id": "saved"}).json()
    roadmap = connected.post("documents", files={"document": ("plan.md", b"One\nTwo\nThree\nFour")}).json()
    base = db.get(Review, "saved")
    base.report = {**base.report, "roadmap": dict(name="plan.md", id=roadmap["document_id"], version=1)}
    db.commit()
    selection = dict(delta["pin"], paths=["a.py", "b.py"])
    data = dict(roadmap_id=roadmap["document_id"], roadmap_version=1, lines=[3, 4],
                selection=selection, baseline_id="saved", request_key=str(uuid4()))

    def blobs(repo, token, suffix="", **params):
        if suffix.startswith("/git/blobs/"):
            return dict(sha=suffix.split("/")[-1], encoding="base64", content="dGVzdA==")
        return remote(repo, token, suffix, **params)

    with patch.object(github, "read", side_effect=blobs), patch("app.api.repository.create_llm_provider") as make:
        for bad in [dict(lines=[1]), dict(roadmap_version=2), dict(memory_ids=["foreign"]),
                    dict(selection=dict(selection, paths=["a.py"])),
                    dict(selection=dict(selection, sha="f"*40))]:
            assert connected.post("repository/reassess", json={**data, **bad}).status_code == 409
        make.assert_not_called()
        model = make.return_value
        model.generate.return_value = json.dumps({"findings": [dict(line=i, status="partial",
            reason="Review", evidence=[2], next_step="Verify", acceptance="Test") for i in [3,4]]})
        saved = connected.post("repository/reassess", json=data)
        assert saved.status_code == 201
        payload = json.loads(model.generate.call_args.args[0][-1].content)
        assert payload["roadmap"] == {"3": "Three", "4": "Four"}
        assert payload["decisions"] == [] and "engineering_decisions" not in payload
        assert saved.json()["report"]["reassessment"]["baseline"] == "saved"
        assert saved.json()["report"]["snapshot"]["sha"] == HEAD
        charged = usage(db, "test-user")["used"]
        assert connected.post("repository/reassess", json=data).json() == saved.json()
        assert usage(db, "test-user")["used"] == charged
        assert model.generate.call_count == 1
        assert connected.get("reviews/saved").json()["report"]["snapshot"]["sha"] == BASE


def test_unlinked_change_includes_all_milestones():
    assert [row["line"] for row in impact(report(), {"other.py"})] == [1, 2, 3, 4]


def test_filtered_tree_keeps_eligibility_and_restricts_metadata():
    from app.services.repository_mcp import selected_rows
    rows = [dict(type="blob", path=path, mode="100644", size=12, sha=BASE)
            for path in ["a.py", "b.py", "secret.py"]]
    assert list(selected_rows(rows)) == ["a.py", "b.py"]
    assert list(selected_rows(rows, ["b.py", "secret.py"])) == ["b.py"]
    assert not selected_rows(rows, [])
