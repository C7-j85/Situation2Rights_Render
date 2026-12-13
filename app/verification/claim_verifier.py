"""Every important claim must point at evidence that exists and (if it quotes) actually contains the quote."""
from __future__ import annotations

from dataclasses import dataclass, field

from app.verification.quotation_validator import verify_quotation


@dataclass
class Claim:
    text: str
    evidence_ids: list[str]
    quote: str = ""
    important: bool = True


@dataclass
class ClaimResult:
    claim: str
    supported: bool
    reasons: list[str] = field(default_factory=list)


def verify_claims(claims: list[Claim], evidence_by_id: dict[str, str]) -> list[ClaimResult]:
    """evidence_by_id maps evidence_id -> verbatim parent text."""
    out = []
    for c in claims:
        reasons = []
        if c.important and not c.evidence_ids:
            reasons.append("important claim has no evidence")
        for eid in c.evidence_ids:
            if eid not in evidence_by_id:
                reasons.append(f"unknown evidence id {eid}")
        if c.quote and c.evidence_ids and not reasons:
            if not any(verify_quotation(c.quote, evidence_by_id[e]).ok for e in c.evidence_ids):
                reasons.append("quotation not found in the cited evidence")
        out.append(ClaimResult(c.text, not reasons, reasons))
    return out
