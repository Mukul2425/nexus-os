"""Offline retrieval probes. Only read dependency sources already installed for the app."""
from importlib.util import find_spec
from pathlib import Path
from statistics import median
from time import perf_counter

from app.services.code_search import Catalog

CASES = {
    "nexus": (
        "api/auth api/documents api/projects api/memories services/planning services/discussion "
        "services/continuity services/github services/weekly services/health services/decision_checks "
        "services/submission services/budget services/changes services/pilot_metrics services/rag/vector_store",
        [
            ("Sign in and expire sessions", "api/auth"),
            ("Upload new document versions", "api/documents"),
            ("Track hourly operation limits", "services/budget"),
            ("Compare changes between saved milestones", "services/continuity"),
            ("Detect dependency cycles", "services/planning"),
            ("Aggregate participant ratings and median savings", "services/pilot_metrics"),
        ]),
    "starlette": (
        "responses config templating websockets applications concurrency background staticfiles "
        "routing authentication requests datastructures formparsers",
        [
            ("Stream a response body", "responses"),
            ("Load environment variables", "config"),
            ("Send websocket messages", "websockets"),
            ("Match incoming routes", "routing"),
            ("Parse multipart form uploads", "formparsers"),
            ("Serve static directories", "staticfiles"),
        ]),
    "click": (
        "formatting parser termui utils exceptions shell_completion testing decorators",
        [
            ("Prompt for confirmation", "termui"),
            ("Isolate command line tests", "testing"),
            ("Wrap help paragraphs", "formatting"),
            ("Shell completion for fish", "shell_completion"),
            ("Handle usage errors", "exceptions"),
            ("Parse long options", "parser"),
        ]),
    # Separate transfer set added after vocabulary tuning. Report misses without retuning.
    "httpx": (
        "_api _auth _config _content _decoders _exceptions _main _multipart _status_codes "
        "_types _urlparse _urls _utils",
        [
            ("Decompress gzip response bytes", "_decoders"),
            ("Supply digest credentials after a challenge", "_auth"),
            ("Encode the upload boundary for form fields", "_multipart"),
            ("Set connection pool limits", "_config"),
            ("Look up the reason phrase for an HTTP code", "_status_codes"),
            ("Normalize the host and port", "_urlparse"),
        ]),
}


def cases():
    for name, (modules, labels) in CASES.items():
        root = (Path(__file__).resolve().parents[1]/"app" if name == "nexus"
                else Path(find_spec(name).origin).parent)
        files = {m+".py": (root/(m+".py")).read_text() for m in modules.split()}
        sizes = [len(v.encode()) for v in files.values()]
        assert len(files) <= 16 and max(sizes) <= 36000 and sum(sizes) <= 192000
        yield name, files, labels


def evaluate():
    results = []
    for name, files, labels in cases():
        timings = []
        for _ in range(5):
            start = perf_counter()
            catalog = Catalog(files)
            ranks = []
            for query, expected in labels:
                matches = [r["path"] for r in catalog.search(query)]
                path = expected + ".py"
                ranks.append(matches.index(path)+1 if path in matches else None)
            timings.append(1000*(perf_counter()-start))
        for (query, _), rank in zip(labels, ranks):
            if not rank or rank > 3:
                print(f"Miss · {name} · {query} · rank {rank}")
        assert not catalog.search("photosynthesis chlorophyll")
        print(name, ranks, f"{median(timings):.2f} ms median build and six searches")
        results.extend(ranks)
    print("Top 1", results.count(1), "Top 3", sum(1 for r in results if r and r <= 3), "of", len(results))
    return results


if __name__ == "__main__":
    evaluate()
