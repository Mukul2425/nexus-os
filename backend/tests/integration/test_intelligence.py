import base64
from hashlib import sha1
from unittest.mock import patch

import pytest

from app.services import github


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
    assert update()["reused"] == 4
    pin["sha"] = "2"*40
    files["app/store.py"] += "\n    commit()"
    del files["docs/notes.md"]
    second = update()
    assert second["fetched"] == 1 and second["reused"] == 2 and len(reads) == 5
    assert set(second["paths"]) == set(files) and first["index_id"] != second["index_id"]
    client.delete("repository")
    assert client.post("repository/index", json=dict(pin, paths=list(files))).status_code == 403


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
