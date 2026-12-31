"""Benchmark metadata filtering locally. --live also compares public Nexus revisions."""
import argparse
from statistics import median
from timeit import repeat

from app.services import github, repository_mcp as mcp


def benchmark():
    rows = [dict(path=f"src/module_{n}.py", type="blob", mode="100644", sha=f"{n:040x}", size=100)
            for n in range(10000)]
    paths = [row["path"] for row in rows[-6:]]

    def full():
        tree = mcp.selected_rows(rows)
        return [tree[path] for path in paths]

    def filtered():
        tree = mcp.selected_rows(rows, paths)
        return [tree[path] for path in paths]

    assert full() == filtered() == rows[-6:]
    for name, fn in [("full", full), ("filtered", filtered)]:
        duration = median(repeat(fn, number=1, repeat=15))
        print(f"{name}: {1000 * duration:.3f} ms median for 6 of 10000 paths")


def live():
    repo = "Mukul2425/nexus-os"
    info = github.identify(repo, None)
    link = github.Connection(repo, info["id"], info["default_branch"], 0, None)
    base = "90248b8d3f66a59aac2c0194ad32e95d4ab733f4"
    sha = next(row["sha"] for row in mcp.branches(link) if row["name"] == "develop")
    pin = mcp.Comparison(repository=repo, branch="develop", base=base, sha=sha)
    history = mcp.compare_commits(link, pin)
    assert history["status"] == "ahead" and history["behind"] == 0
    assert len(history["commits"]) == min(10, history["ahead"])
    print("PASS public history", base[:8], sha[:8], history["ahead"], "ahead")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    benchmark()
    if parser.parse_args().live:
        live()
