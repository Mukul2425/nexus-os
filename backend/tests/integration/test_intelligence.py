import base64
from hashlib import sha1
from unittest.mock import patch

import pytest

from app.services import code_search, github


@pytest.fixture
def repo(client):
    github._links.clear()
    pin = dict(repository="team/project", branch="main", sha="1" * 40)
    files = {"app/auth.py": "from .store import save\n\ndef register_account(name):\n    save(name)",
             "app/store.py": "def save(name):\n    records.append(name)",
             "tests/test_auth.py": "from app.auth import register_account\ndef test_signup():\n    register_account('demo')",
             "docs/notes.md": "Internal planning notes only"}
    reads = []

    def read(name, token, suffix="", **kwargs):
        assert name == pin["repository"]
        if not suffix:
            return dict(id=100, full_name=name, default_branch="main")
        if suffix == "/branches":
            return [dict(name="main", commit={"sha":pin["sha"]})]
        rows = [dict(path=p, type="blob", mode="100644", size=len(t.encode()),
                     sha=sha1(t.encode()).hexdigest()) for p,t in files.items()]
        if suffix == "/git/trees/" + pin["sha"]:
            return dict(truncated=False, tree=rows)
        row = next(r for r in rows if suffix == "/git/blobs/" + r["sha"])
        reads.append(row["path"])
        return dict(sha=row["sha"], encoding="base64",
                    content=base64.b64encode(files[row["path"]].encode()).decode())

    with patch.object(github, "read", side_effect=read):
        client.put("repository", json={"repository":pin["repository"]}).raise_for_status()
        yield pin, files, reads
    github._links.clear()


def test_refresh_only_fetches_changed_blobs(client, repo):
    pin, files, reads = repo
    def update():
        return client.post("repository/index", json=dict(pin, paths=list(files))).raise_for_status().json()
    first = update()
    assert first["fetched"] == 4 and "records.append" not in str(first)
    with patch.object(code_search, "tokenize", wraps=code_search.tokenize) as tokenize:
        index = update()
        assert index["reused"] == 4
        client.post("repository/search", json=dict(pin, index_id=index["index_id"],
                                                    query="register")).raise_for_status()
        tokenize.assert_not_called()
    pin["sha"] = "2"*40
    files["app/store.py"] += "\n    commit()"
    del files["docs/notes.md"]
    with patch.object(code_search, "tokenize", wraps=code_search.tokenize) as tokenize:
        second = update()
        tokenize.assert_called_once_with("app/store.py", files["app/store.py"])
    assert second["fetched"] == 1 and second["reused"] == 2 and len(reads) == 5
    assert set(second["paths"]) == set(files) and first["index_id"] != second["index_id"]
    client.delete("repository")
    assert client.post("repository/index", json=dict(pin, paths=list(files))).status_code == 403


def test_large_line_count_search_without_retained_catalog(client, repo):
    pin, files, _ = repo
    files["app/store.py"] = "\n"*6001 + "return invoice()"
    index = client.post("repository/index", json=dict(pin, paths=list(files))).json()
    assert next(iter(github._links.values())).index.snapshot.cached is None
    data = dict(pin, index_id=index["index_id"], query="invoice")
    assert client.post("repository/search", json=data).json()["hits"][0]["line"] == 6002


def test_index_limits_and_failed_refresh(client, repo):
    pin, files, reads = repo
    def update(paths):
        return client.post("repository/index", json=dict(pin, paths=paths))
    assert update([".env"]).status_code == update(["app/auth.py"]*2).status_code == 422
    assert update(["x"]*17).status_code == 422 and not reads
    files.update({f"x{i}.py": "x"*35000 for i in range(6)})
    assert update(list(files)).status_code == 413 and not reads
    result = update(["app/store.py"]).json()
    files["broken.py"] = "bad\0content"
    assert update(["broken.py"]).status_code == 422
    assert next(iter(github._links.values())).index.snapshot.id == result["index_id"]


def indexed(client, repo):
    pin, files, _ = repo
    result = client.post("repository/index", json=dict(pin, paths=list(files))).raise_for_status().json()
    return dict(pin, index_id=result["index_id"])


def test_search_uses_content_and_related_terms(client, repo):
    body = indexed(client, repo)
    with patch("app.api.repository.create_llm_provider") as provider:
        results = client.post("repository/search", json=dict(body, query="Persist records")).json()
        assert results["hits"][0]["path"] == "app/store.py"
        assert results["hits"][0]["line"] == 2
        hits = client.post("repository/search", json=dict(body, query="registration")).json()["hits"]
        assert any(h["path"] == "app/auth.py" and h["line"] == 3 for h in hits)
        assert not client.post("repository/search", json=dict(body, query="satellite telemetry")).json()["hits"]
        provider.assert_not_called()
    assert len(repo[2]) == 4


def test_search_rejects_stale_pin_session_and_index(client, repo):
    body = dict(indexed(client, repo), query="registration")
    assert client.post("repository/search", json=dict(body, index_id="old")).status_code == 409
    assert client.post("repository/search", json=dict(body, branch="other")).status_code == 409
    repo[0]["sha"] = "3"*40
    assert client.post("repository/search", json=body).status_code == 409
    client.delete("repository")
    assert client.post("repository/search", json=body).status_code == 403
    client.put("repository", json={"repository":body["repository"]}).raise_for_status()
    assert client.post("repository/search", json=body).status_code == 409


def test_search_tracks_dependents_and_unresolved_imports(client, repo):
    pin, files, _ = repo
    files["app/store.py"] += "\nfrom .unindexed import cache"
    data = client.post("repository/index", json=dict(pin, paths=list(files))).json()
    assert data["unresolved"] == 1
    assert len(data["imports"]) == 2
    request = dict(pin, index_id=data["index_id"], query="records")
    hit = client.post("repository/search", json=request).json()["hits"][0]
    assert hit["imports"] == []
    assert hit["dependents"] == [dict(path="app/auth.py", hops=1), dict(path="tests/test_auth.py", hops=2)]


def guide_body(client, repo, text=b"Register accounts\nBuild a telescope"):
    doc = client.post("documents", files={"document": ("plan.md", text)}).json()
    return dict(indexed(client, repo), roadmap_id=doc["document_id"], roadmap_version=1, lines=[1,2])


def test_preview_keeps_unknowns_distinct_and_matches_original_lines(client, repo):
    data = guide_body(client, repo)
    result = client.post("repository/guide", json=data).raise_for_status().json()
    assert result["matches"][0]["direct"] and not result["matches"][1]["paths"]
    assert "app/store.py" in [e["path"] for e in result["excerpts"]]
    assert "Internal planning" not in str(result)
    for item in result["excerpts"]:
        for row in item["lines"]:
            assert row["text"] == repo[1][item["path"]].splitlines()[row["number"]-1]
    assert client.post("repository/guide", json=data).json() == result
    for change in [dict(lines=[1,1]), dict(lines=[3]), dict(roadmap_version=2)]:
        assert client.post("repository/guide", json=dict(data, **change)).status_code in {409,422}


def test_balanced_preview_and_budgets(client, repo):
    _, files, _ = repo
    files.clear()
    goals = ["feature" + chr(97+i) for i in range(8)]
    for goal in goals:
        files[goal + ".py"] = "x"*1400 + "\n" + ("def " + goal + "():\n") + ("x"*900+"\n")*12
    data = dict(guide_body(client, repo, "\n".join(goals).encode()), lines=list(range(1,9)))
    result = client.post("repository/guide", json=data).raise_for_status().json()
    assert len(result["excerpts"]) == 8 and all(m["direct"] for m in result["matches"])
    assert result["skipped_lines"] == 8 and result["bytes"] <= 18000
    assert result["line_count"] <= 180


def test_guided_review_requires_exact_preview_and_preserves_citations(client, repo):
    from uuid import uuid4
    import json
    repo[1]["app/auth.py"] = "\n"*20 + repo[1]["app/auth.py"] + "\n"*3 + "\npass"*12 + "\nOMITTED"
    body = guide_body(client, repo)
    preview = client.post("repository/guide", json=body).json()
    request = dict(body, approval=preview["approval"], request_key=str(uuid4()))
    with patch("app.api.repository.create_llm_provider") as make:
        for change in [dict(approval="a"*64), dict(lines=[1]), dict(memory_ids=["any"])]:
            assert client.post("repository/guided-review", json=dict(request, **change)).status_code == 409
        make.assert_not_called()
        def generate(messages, **kwargs):
            raw = messages[-1].content
            assert "OMITTED" not in raw and "Internal planning" not in raw
            payload = json.loads(raw)
            n = next(int(k) for k,v in payload["snapshot"].items() if "def register_account" in v)
            assert payload["source_lines"][str(n)] == 23
            return json.dumps({"findings": [dict(line=i, status="partial" if i==1 else "implemented",
                    reason="Evidence", evidence=[n], next_step="Check", acceptance="Pass")
                    for i in [1,2]]})
        make.return_value.generate.side_effect = generate
        saved = client.post("repository/guided-review", json=request).raise_for_status().json()
        assert saved["report"]["findings"][0]["evidence"][0]["url"].endswith("/app/auth.py#L23")
        assert saved["report"]["guidance"]["withheld"] == [2]
        assert saved["report"]["findings"][1]["status"] == "unknown"
        assert "excerpts" not in saved["report"]["guidance"]
        assert "OMITTED" not in str(saved)
        client.delete("repository")
        assert client.post("repository/guided-review", json=request).json() == saved
        assert make.return_value.generate.call_count == 1
        assert client.get("reviews/" + saved["id"] + "/plan").status_code == 200


def test_preview_needs_no_provider_or_uploaded_roadmap(client, repo, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "HOSTED_PREVIEW", True)
    monkeypatch.setattr(settings, "DEMO_ONLY", True)
    pin, files, _ = repo
    index = client.post("repository/index", json=dict(pin, paths=list(files))).json()
    query = dict(pin, index_id=index["index_id"], goals=["Register account", "photography"])
    with patch("app.api.repository.create_llm_provider") as model:
        result = client.post("repository/preview", json=query).raise_for_status().json()
        assert result["matches"][0]["direct"] and not result["matches"][1]["paths"]
        assert "approval" not in result and client.get("reviews").json() == []
        for goals in ([], [" "], ["x"*321], ["test"]*9):
            assert client.post("repository/preview", json=dict(query, goals=goals)).status_code == 422
        pin["sha"] = "4"*40
        assert client.post("repository/preview", json=query).status_code == 409
        model.assert_not_called()
