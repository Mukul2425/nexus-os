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

def run_order(*items, regressions=()):
    from app.services.planning import schedule
    findings = [dict(line=i, milestone=text, status=status, decision=decision,
                     note="Remember", next_step="Change", acceptance="Verify")
                for i, (text, status, decision) in enumerate(items, 1)]
    return schedule(findings, dependencies(findings), regressions)


def test_accepted_task_cannot_jump_a_prerequisite():
    tasks = run_order(("[UI] Screen [depends: API]", "partial", "accepted"),
                      ("[API] Routes [depends: DB]", "partial", "pending"),
                      ("[DB] Storage", "missing", "pending"),
                      ("[TEST] Verify [depends: UI, DB]", "unknown", "pending"))
    assert [(t["line"], t["stage"]) for t in tasks] == [(3, 1), (2, 2), (1, 3), (4, 4)]
    assert tasks[2]["priority"] == "Accepted action"


def test_blocked_prerequisites_propagate():
    tasks = run_order(("[AA] One [depends: BB]", "partial", "pending"),
                      ("[BB] Two [depends: AA]", "partial", "pending"),
                      ("[CC] Three [depends: BB]", "partial", "accepted"),
                      ("[DD] Ignored", "partial", "dismissed"),
                      ("[EE] Next [depends: DD]", "unknown", "pending"))
    assert len(tasks) == 4 and all(t["stage"] is None and t["blockers"] for t in tasks)


def test_priority_and_completed_prerequisites():
    tasks = run_order(("[DB] Done", "implemented", "pending"),
                      ("Task [depends: DB]", "missing", "pending"),
                      ("Concern", "partial", "pending"),
                      ("Accepted", "partial", "accepted"), regressions={3})
    assert [t["line"] for t in tasks] == [4, 3, 2]
    assert all(t["stage"] == 1 for t in tasks)
    assert tasks[1]["priority"] == "Check regression"

def test_unselected_duplicate_id_blocks_work_without_storing_hidden_text():
    from app.services.planning import coverage, graph
    original = {1: "[AA] Selected", 2: "[aa] Unselected confidential line", 3: "Next [depends: AA]"}
    analysis = coverage(original, [1, 3], {})
    assert analysis["duplicates"] == [1] and "confidential" not in str(analysis)
    nodes = graph(dict(analysis=analysis, findings=[dict(line=n, milestone=original[n]) for n in [1, 3]]))
    assert nodes[1]["issues"] and nodes[3]["needs"] == [1]


def test_unreviewed_preview_is_bounded_and_counts_all_lines():
    from app.services.planning import coverage
    analysis = coverage({i: "Text" for i in range(1, 200)}, [1], {})
    assert analysis["total"] == 199 and analysis["skipped"] == list(range(2, 22))


def test_malformed_or_excessive_dependencies_never_schedule():
    for suffix in ("[depends: DB", "[depends: ", "[depends: AA,BB,CC,DD,EE,FF,GG,HH,II]"):
        task = run_order(("Ship " + suffix, "unknown", "pending"))[0]
        assert task["stage"] is None and task["blockers"]


def test_typescript_reexports_cycles_and_ambiguity():
    from app.services.planning import import_map, trace
    edges, unresolved = import_map({
        "src/main.ts": 'export { box } from "./ui.js";',
        "src/ui.tsx": 'import "./main";\nimport "./other";',
        "src/other.ts": "", "src/other.tsx": ""
    })
    assert unresolved == 1
    assert trace(edges, "src/main.ts") == [dict(path="src/ui.tsx", hops=1)]
    assert trace(edges, "src/main.ts", reverse=True) == [dict(path="src/ui.tsx", hops=1)]
