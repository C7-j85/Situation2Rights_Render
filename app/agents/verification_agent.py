"""Independent Verification Agent: purely deterministic checks against the indexed source documents."""
from __future__ import annotations

import re
from datetime import date

from app.rag.evidence_builder import KnowledgeStore
from app.verification.citation_verifier import verify_citation
from app.verification.claim_verifier import Claim, verify_claims
from app.verification.effective_date_validator import check_effective
from app.verification.quotation_validator import verify_quotation

EXC_RX = re.compile(r"\b(Provided that|Explanation|Nothing in|save as|except|subject to|notwithstanding)\b", re.I)
QUOTED = re.compile(r"[\"\u201c]([^\"\u201d]{25,})[\"\u201d]")
# doc commencement dates that were established from the document itself (Constitution only)
COMMENCEMENT = {"constitution-of-india": ("1950-01-26", "2026-05-01")}


def _kind_num(e: dict) -> tuple[str, str]:
    return e["provision_kind"], e["provision_number"]


def run(store: KnowledgeStore, evidence: list[dict], rights: list[dict], counter: list[dict], limitation: list[dict],
        user_state: str, incident_date: str) -> dict:
    by_id = {e["evidence_id"]: e for e in evidence}
    try:
        rel = date.fromisoformat(incident_date) if incident_date else None
    except ValueError:
        rel = None
    results, rejected = {}, []
    for r in rights:
        e = by_id.get(r["evidence_id"])
        checks, warnings, ok = {}, [], True
        if e is None:
            results[r["evidence_id"]] = {"status": "rejected", "checks": {"evidence_exists": False}, "warnings": ["unknown evidence id"]}
            rejected.append(r["evidence_id"]); continue
        kind, num = _kind_num(e)
        c = verify_citation(store, kind, num, e["doc_id"])
        checks["provision_exists"], checks["belongs_to_document"], checks["in_force_in_edition"] = c.exists, c.belongs_to_expected_document, c.in_force
        if not (c.exists and c.belongs_to_expected_document):
            ok = False
        if not c.in_force:
            warnings.append("This provision is shown as omitted/repealed in the indexed edition.")
        juris = e["jurisdiction"]
        checks["jurisdiction_ok"] = juris in ("India (Union)", user_state or "") or not user_state
        if not checks["jurisdiction_ok"]:
            warnings.append(f"Provision belongs to {juris}, which differs from the stated state ({user_state}).")
        comm = COMMENCEMENT.get(e["doc_id"])
        ef = check_effective(rel, comm[0], comm[1]) if comm else None
        checks["effective_date"] = ef.status if ef else "unverifiable"
        if ef is None:
            warnings.append("Commencement/effective date of this document is not established in the index; effective date unverified.")
        elif ef.status in ("not_yet_in_force",):
            ok = False
        elif ef.status == "after_edition":
            warnings.append(ef.detail)
        q = r.get("supporting_quote", "")
        checks["quotation_matches_source"] = (verify_quotation(q, e["parent_text"], 5).ok if q else None)
        if q and not checks["quotation_matches_source"]:
            ok = False
        expl = " ".join([r.get("reasoning", ""), r.get("plain_explanation", "")])
        bad = [m for m in QUOTED.findall(expl) if not verify_quotation(m, e["parent_text"], 5).ok]
        checks["no_unsupported_quotations_in_explanation"] = not bad
        if bad:
            warnings.append("Explanation quotes wording that is not in the source text; quotation removed from view.")
            ok = False
        has_exc = bool(EXC_RX.search(e["parent_text"]))
        checks["exceptions_represented"] = (not has_exc) or bool(r.get("exceptions")) or bool(r.get("conditions"))
        if not checks["exceptions_represented"]:
            warnings.append("The provision text contains provisos/exceptions/qualifications that the analysis did not discuss - read the full text.")
        st = "rejected" if not ok else ("verified_with_warnings" if warnings else "verified")
        results[r["evidence_id"]] = {"status": st, "checks": checks, "warnings": warnings}
        if st == "rejected":
            rejected.append(r["evidence_id"])
    claims = [Claim(f"{r['evidence_id']} classified {r['classification']}", [r["evidence_id"]], r.get("supporting_quote", ""))
              for r in rights if r["classification"] in ("applicable", "conditionally_applicable")]
    claims += [Claim(f"counter-point on {p['evidence_id']}", [p["evidence_id"]]) for p in counter]
    cr = verify_claims(claims, {k: v["parent_text"] for k, v in by_id.items()})
    unsupported = [c.claim for c in cr if not c.supported]
    lim_ok = all(a["status"] == "cannot_calculate" or (a.get("rule_id") and a.get("source")) for a in limitation)
    return {"per_item": results, "rejected": rejected, "unsupported_claims": unsupported, "deadline_rules_verified": lim_ok,
            "summary": {"items": len(results), "verified": sum(v["status"].startswith("verified") for v in results.values()),
                        "rejected": len(rejected)}}
