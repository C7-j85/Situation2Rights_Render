"""Quotation must match the indexed original text (whitespace/quote-style tolerant, otherwise exact)."""
from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher

from app.rag.cleaning import normalise_for_compare


@dataclass
class QuoteCheck:
    verdict: str          # exact | normalised_match | mismatch
    similarity: float
    detail: str

    @property
    def ok(self) -> bool:
        return self.verdict in ("exact", "normalised_match")


def verify_quotation(quote: str, source_text: str, min_words: int = 3) -> QuoteCheck:
    if len(quote.split()) < min_words:
        return QuoteCheck("mismatch", 0.0, f"quotation shorter than {min_words} words cannot be verified")
    if quote in source_text:
        return QuoteCheck("exact", 1.0, "verbatim substring of the source text")
    q, s = normalise_for_compare(quote), normalise_for_compare(source_text)
    if q in s:
        return QuoteCheck("normalised_match", 1.0, "matches after whitespace/quotation-mark normalisation")
    m = SequenceMatcher(None, q, s, autojunk=False).find_longest_match(0, len(q), 0, len(s))
    sim = m.size / max(1, len(q))
    return QuoteCheck("mismatch", round(sim, 3), "quotation is not present in the source text")
