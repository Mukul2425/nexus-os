from app.services.planning import dependencies, imports


def graph(*lines):
    return dependencies([dict(line=i, milestone=text) for i, text in enumerate(lines, 1)])


def test_dependency_ids_and_transitive_links():
    nodes = graph("- [ ] [AUTH] Login", "[DB] Data", "[API] Routes [depends: auth, DB, db]",
                  "Release [depends: API]")
    assert nodes[3]["needs"] == [1, 2] and nodes[4]["needs"] == [3]
    assert all(not n["issues"] for n in nodes.values())


def test_cycle_members_only():
    nodes = graph("[AA] One [depends: BB]", "[BB] Two [depends: AA]", "After [depends: AA]")
    assert nodes[1]["issues"] == nodes[2]["issues"] == ["Dependency cycle"]
    assert not nodes[3]["issues"]
    assert "Dependency cycle" in graph("[AA] Self [depends: aa]")[1]["issues"]


def test_bad_or_ambiguous_references():
    nodes = graph("[UI] A", "[ui] B", "C [depends: UI]", "D [depends: absent]", "E [depends: ]")
    assert all(n["issues"] for n in nodes.values())
    assert not nodes[3]["needs"]


def test_imports_only_resolve_selected_paths():
    files = {"backend/app/main.py": "from app.api import run\nfrom . import api\nimport external",
             "backend/app/api.py": "raise Exception('never execute')",
             "frontend/pages/home.tsx": 'import { X } from "../components/widget";',
             "frontend/components/widget/index.ts": "export const X = 1"}
    assert imports(files) == [
        dict(source="backend/app/main.py", line=1, target="backend/app/api.py"),
        dict(source="frontend/pages/home.tsx", line=1, target="frontend/components/widget/index.ts")]
    assert not imports({"a.py": "import service", "b/service.py": "", "c/service.py": ""})
