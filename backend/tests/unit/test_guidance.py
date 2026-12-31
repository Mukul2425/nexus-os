import pytest
from app.services.guidance import check_support


@pytest.mark.parametrize("path, text, label", [
    ("feature.py", "def render_invoice(): ...", "implemented"),
    ("test_invoice.py", "assert make_invoice()", "implemented"),
    ("InvoiceTest.java", "assertTrue(buildInvoice());", "implemented"),
    ("app.ts", "function buildInvoice() {}", "implemented"),
    ("app.py", "raise ValueError('missing invoice id')", "missing"),
    ("docs.md", "Create an invoice", "partial"),
    ("app.ts", "// invoice support", "implemented"),
    ("app.py", "def fetch_projects():", "partial"),
    ("app.py", "from .invoice import make_invoice", "implemented"),
    ("app.py", "missing unrelated feature", "missing"),
    ("app.py", "invoice not implemented", "implemented"),
])
def test_withhold_weak_citations(path, text, label):
    row = dict(milestone="[UI] Generate invoice", status=label, line=3,
               evidence=[dict(path=path, text=text)])
    assert check_support([row]) == [3]
    assert row["status"] == "unknown" and not row["evidence"]


def test_keep_direct_code_or_explicit_missing_evidence():
    direct = dict(milestone="Generate invoice", status="partial", line=3,
                  evidence=[dict(path="service.py", text="return build_invoice(items)")])
    absent = dict(milestone="Invoice preview", status="missing", line=4,
                  evidence=[dict(path="scope.md", text="Invoice preview is not yet implemented")])
    assert check_support([direct, absent]) == []
    assert direct["evidence"] and absent["evidence"]


def test_offline_retrieval_corpora():
    from evaluation.guided import evaluate
    ranks = evaluate()
    assert len(ranks) == 24
    assert sum(r is not None and r <= 3 for r in ranks[:18]) >= 16
    assert sum(r is not None and r <= 3 for r in ranks[18:]) >= 4
