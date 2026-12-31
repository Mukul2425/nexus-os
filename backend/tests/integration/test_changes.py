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
