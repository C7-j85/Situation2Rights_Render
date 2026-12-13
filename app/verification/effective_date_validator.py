"""Effective-date check.

What can be verified: the document's commencement date and the date its text is stated to be
current to. What cannot (yet) be verified: the individual amendment date of each provision - those
live only in footnotes, which are stored per page, not machine-linked. The result says so.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass
class EffectiveCheck:
    status: str          # verified_in_range | not_yet_in_force | after_edition | unverifiable
    detail: str


def check_effective(relevant_date: date | None, commencement: str, edition_as_on: str) -> EffectiveCheck:
    if relevant_date is None:
        return EffectiveCheck("unverifiable", "no relevant date supplied")
    if not commencement:
        return EffectiveCheck("unverifiable", "document commencement date not recorded")
    c = date.fromisoformat(commencement)
    if relevant_date < c:
        return EffectiveCheck("not_yet_in_force", f"relevant date precedes commencement ({commencement})")
    if edition_as_on and relevant_date > date.fromisoformat(edition_as_on):
        return EffectiveCheck("after_edition", f"relevant date is after the edition date ({edition_as_on}); later amendments are not checked")
    return EffectiveCheck("verified_in_range", "within document commencement and edition dates; per-provision amendment dates not verified")
