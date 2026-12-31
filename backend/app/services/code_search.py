"""Local, deterministic source retrieval. No network, execution or embedding service."""
from collections import Counter
from math import log, sqrt
import re

import numpy as np

# Map common product vocabulary to code terms before fitting the local semantic space.
GROUPS = (
    "signup register registration onboarding enroll createaccount",
    "signin login authenticate authentication auth logon",
    "logout signout revoke",
    "persist persistence save store insert write",
    "delete remove erase destroy purge",
    "find lookup locate search retrieve retrieval query",
    "upload ingest importfile ingestion",
    "permission authorize authorization access",
    "retry retries backoff",
    "environment environ env getenv dotenv",
    "isolate isolated isolation",
    "cli commandline",
    "cache caching memoize",
    "export download",
    "notify notification alert",
    "billing payment charge checkout",
    "validate validation verify verification",
    "message chat conversation",
)
CONCEPT = {term: group.split()[0] for group in GROUPS for term in group.split()}
STOP = set(("the and for with from this that into can add allow enable implement support make use "
            "function def import return async await const let var class new public private true false "
            "none self file app src com backend frontend py ts js test tests spec code feature should "
            "how does where when which what are users user have has").split())


def terms(text):
    split = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text).casefold()
    split = re.sub(r"\b(sign|log)[ _-]+(in|up|out)\b", r"\1\2", split)
    split = re.sub(r"\bcreate (?:an? )?account\b", "createaccount", split)
    for word in re.findall(r"[^\W_]+", split):
        if len(word) < 3 or word in STOP or word.isdecimal():
            continue
        if len(word) > 4 and word.endswith("s") and not word.endswith("ss"):
            word = word[:-1]
        yield word
        if word in CONCEPT:
            yield "@" + CONCEPT[word]


def tokenize(path, content):
    lines = []
    skipped = 0
    counts = Counter(list(terms(path)) * 3)
    for n, text in enumerate(content.split("\n"), 1):
        if not text.strip():
            continue
        if len(text.encode()) > 1200:
            skipped += 1
            continue
        words = frozenset(terms(text))
        counts.update(words)
        lines.append((n, text.rstrip("\r"), words))
    return lines, counts, skipped


class Catalog:
    """Reuse unchanged source records and fit a projection to the current file set."""
    def __init__(self, files, previous=None):
        self.files = files
        self.paths = list(files)
        self.records = {}
        self.lines = {}
        self.skipped = 0
        vectors = []
        freq = Counter()
        for path, content in files.items():
            if previous and previous.files.get(path) == content:
                record = previous.records[path]
            else:
                record = tokenize(path, content)
            self.records[path] = record
            lines, counts, skipped = record
            self.skipped += skipped
            vectors.append(counts)
            freq.update(counts.keys())
            self.lines[path] = lines
        self.idf = {word: 1 + log((len(files) + 1) / (df + 1)) for word, df in freq.items()}
        self.vectors = []
        for counts in vectors:
            v = {k: (1 + log(n)) * self.idf[k] for k,n in counts.items()}
            norm = sqrt(sum(w*w for w in v.values())) or 1
            self.vectors.append({k:w/norm for k,w in v.items()})
        gram = np.array([[sum(v[k] * u[k] for k in v.keys() & u.keys())
                          for u in self.vectors] for v in self.vectors], dtype=float)
        self.projector = np.eye(len(files))
        if len(files) >= 4:
            eigenvalues, axes = np.linalg.eigh(gram)
            # Avoid splitting tied components or discarding all query information.
            rank = max(2, len(files)//2)
            if eigenvalues[-rank] - eigenvalues[-rank-1] > 1e-6:
                basis = axes[:, -rank:]
                self.projector = basis @ basis.T

    def search(self, query):
        wanted = set(terms(re.sub(r"\[[^\]]*\]", " ", query))) & self.idf.keys()
        if not wanted:
            return []
        direct = np.array([sum(v.get(k, 0) * self.idf[k] for k in wanted) for v in self.vectors])
        latent = self.projector @ direct
        results = []
        for i,path in enumerate(self.paths):
            lines = self.lines[path]
            if direct[i] <= 0 or not lines:
                continue
            def strength(line):
                return sum(self.idf[k] for k in wanted & line[2])
            line, text, tokens = max(lines, key=strength)
            matched = sorted(wanted & (tokens | set(terms(path))))
            # Require a source or path match even for related latent topics.
            if not matched:
                continue
            score = direct[i] * .8 + max(0, latent[i]) * .2 + .25 * len(matched)
            results.append(dict(path=path, line=line, text=text[:240], score=round(float(score), 5),
                                matches=[m.replace("@", "related: ") for m in matched],
                                source_match=bool(tokens & wanted)))
        return sorted(results, key=lambda r: (-r["score"], r["path"]))
