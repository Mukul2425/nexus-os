from evaluation.release_accuracy import labels, score, totals
from evaluation.continuity_smoke import CASES


def test_gate_rejects_wrong_citations_and_empty_provider_results():
    expected = labels(CASES[0][0], True)
    rows = score(expected, [{"line": 1, "status": "implemented", "evidence": [{"line":1, "text":"unrelated"}]}])
    assert rows[0]["correct"] and not rows[0]["grounded"]
    assert sum(row["correct"] for row in rows) == 1
    assert not totals(rows * 6)["passed"]
    assert not totals([])["passed"]


def test_labeled_gate_needs_all_revisions_and_no_unsupported_completion():
    rows = []
    for repo, *_ in CASES:
        for newer in (False, True):
            expected = labels(repo, newer)
            rows.extend(score(expected, [dict(line=i, status=status,
                evidence=[] if status == "unknown" else [dict(line=1, text=marker)])
                for i, (_, status, marker) in enumerate(expected, 1)]))
    assert totals(rows)["passed"]
    rows[0]["grounded"] = False
    assert not totals(rows)["passed"]
