"""BM25 keyword index (rank-bm25 when installed, otherwise an equivalent built-in Okapi BM25).

The persisted artefact is JSON (tokenised corpus + ids); the BM25 object is rebuilt on load.
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from pathlib import Path

try:
    from rank_bm25 import BM25Okapi as _RankBM25
except Exception:  # pragma: no cover - exercised when rank-bm25 is absent
    _RankBM25 = None

_STOP = {"the", "a", "an", "of", "to", "in", "and", "or", "is", "are", "be", "by", "for", "on", "at", "as",
         "it", "its", "that", "this", "with", "from", "was", "were", "has", "have", "had", "i", "my", "me"}


def tokenize(text: str) -> list[str]:
    toks = re.findall(r"[a-z0-9]+", text.lower())
    return [t for t in toks if t not in _STOP]


class _SimpleBM25:
    """Okapi BM25 (k1=1.5, b=0.75) - same formula family as rank_bm25.BM25Okapi."""

    def __init__(self, corpus: list[list[str]], k1: float = 1.5, b: float = 0.75, epsilon: float = 0.25):
        self.k1, self.b = k1, b
        self.corpus_size = len(corpus)
        self.doc_len = [len(d) for d in corpus]
        self.avgdl = sum(self.doc_len) / max(1, self.corpus_size)
        self.tf = [Counter(d) for d in corpus]
        df: Counter = Counter()
        for d in self.tf:
            df.update(d.keys())
        self.idf: dict[str, float] = {}
        neg, total = [], 0.0
        for w, f in df.items():
            v = math.log((self.corpus_size - f + 0.5) / (f + 0.5))
            self.idf[w] = v; total += v
            if v < 0:
                neg.append(w)
        avg_idf = total / max(1, len(self.idf))
        for w in neg:
            self.idf[w] = epsilon * avg_idf

    def get_scores(self, query: list[str]) -> list[float]:
        scores = [0.0] * self.corpus_size
        for q in query:
            idf = self.idf.get(q)
            if idf is None:
                continue
            for i, tf in enumerate(self.tf):
                f = tf.get(q, 0)
                if f:
                    scores[i] += idf * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * self.doc_len[i] / self.avgdl))
        return scores


class BM25Index:
    def __init__(self, ids: list[str], tokens: list[list[str]]):
        self.ids, self.tokens = ids, tokens
        self.backend = "rank_bm25" if _RankBM25 else "builtin"
        self._bm = (_RankBM25 if _RankBM25 else _SimpleBM25)(tokens)

    @classmethod
    def build(cls, ids: list[str], texts: list[str]) -> "BM25Index":
        return cls(ids, [tokenize(t) for t in texts])

    def search(self, query: str, k: int = 20) -> list[tuple[str, float]]:
        q = tokenize(query)
        if not q:
            return []
        scores = self._bm.get_scores(q)
        ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:k]
        return [(self.ids[i], float(scores[i])) for i in ranked if scores[i] > 0]

    def save(self, path: str | Path) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(json.dumps({"ids": self.ids, "tokens": self.tokens}), encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> "BM25Index":
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(d["ids"], d["tokens"])
