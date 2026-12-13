"""Document / version metadata shared by every chunk."""
from __future__ import annotations

from dataclasses import dataclass, asdict


@dataclass
class DocumentMeta:
    doc_id: str                 # stable id, e.g. "constitution-of-india"
    version_id: str             # e.g. "constitution-of-india@2026-05-01"
    title: str
    doc_type: str               # constitution | central_act | karnataka_act | rule | notification | judgment
    jurisdiction: str           # "India (Union)" | "Karnataka"
    source_authority: str
    source_url: str             # official landing page / URL on record ("" if unknown)
    sha256: str
    edition_as_on: str = ""     # date the text is stated to be current to (NOT the commencement date)
    publication_date: str = ""
    commencement_date: str = ""  # effective date of the instrument itself ("" if not established)
    file_origin: str = "downloaded"  # downloaded | user_supplied
    local_path: str = ""

    def to_dict(self) -> dict:
        return asdict(self)
