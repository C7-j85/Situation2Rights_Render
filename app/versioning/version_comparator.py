"""Provision-level comparison between two versions of the same document."""
from __future__ import annotations

from difflib import SequenceMatcher

from app.rag.cleaning import normalise_for_compare


def compare_provisions(old: list[dict], new: list[dict]) -> dict:
    o = {p["id"]: p for p in old}
    n = {p["id"]: p for p in new}
    added = sorted(set(n) - set(o))
    removed = sorted(set(o) - set(n))
    changed, unchanged = [], 0
    for pid in sorted(set(o) & set(n)):
        a, b = normalise_for_compare(o[pid]["text"]), normalise_for_compare(n[pid]["text"])
        if a == b and o[pid].get("status") == n[pid].get("status"):
            unchanged += 1
        else:
            changed.append({"id": pid, "similarity": round(SequenceMatcher(None, a, b).ratio(), 4),
                            "status_old": o[pid].get("status"), "status_new": n[pid].get("status")})
    return {"added": added, "removed": removed, "changed": changed, "unchanged": unchanged}
