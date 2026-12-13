"""Catalogue of the legal documents shipped in data/raw and how each should be treated.

`index=False` documents are registered and hashed but NOT used as legal evidence (see `note`).
Source URLs are the official *site* the user said the file came from; the exact download URL was not
recorded, so `source_url` is the authority's site and `file_origin` is "user_supplied".
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DocSpec:
    doc_id: str
    file: str                 # path relative to data/raw
    title: str
    short: str
    doc_type: str             # central_act | karnataka_act | rule
    jurisdiction: str
    unit: str                 # section | rule
    authority: str
    source_url: str
    index: bool = True
    note: str = ""


CATALOG: list[DocSpec] = [
    DocSpec("rte-act-2009", "central_acts/right-of-children-to-free-and-compulsory-education-act-2009.pdf",
            "Right of Children to Free and Compulsory Education Act, 2009", "RTE Act 2009", "central_act", "India (Union)",
            "section", "Gazette of India (scanned copy, OCR'd)", "https://www.indiacode.nic.in/",
            note="Scanned image PDF; text obtained by OCR and may contain recognition errors. Verify against the official copy."),
    DocSpec("bnss-2023", "central_acts/bharatiya-nagrik-suraksha-sanhita-2023.pdf", "Bharatiya Nagarik Suraksha Sanhita, 2023",
            "BNSS 2023", "central_act", "India (Union)", "section", "Gazette of India (Extraordinary)", "https://www.indiacode.nic.in/"),
    DocSpec("bns-2023", "central_acts/baratiya-nyaya-sanhitha-2023.pdf", "Bharatiya Nyaya Sanhita, 2023", "BNS 2023",
            "central_act", "India (Union)", "section", "Government of India", "https://www.indiacode.nic.in/"),
    DocSpec("pcr-act-1955", "central_acts/protection-of-civil-rights-act-1955.pdf", "Protection of Civil Rights Act, 1955",
            "PCR Act 1955", "central_act", "India (Union)", "section", "Government of India", "https://www.indiacode.nic.in/",
            note="Text layer is partly out of order (footnotes interleaved; section 2 heading missing)."),
    DocSpec("scst-poa-act-1989", "central_acts/The_Scheduled_Castes_and_Scheduled_Tribes_act.pdf",
            "Scheduled Castes and Scheduled Tribes (Prevention of Atrocities) Act, 1989", "SC/ST (PoA) Act 1989",
            "central_act", "India (Union)", "section", "Government of India", "https://www.indiacode.nic.in/",
            note="Only 7 pages: appears to be an abridged copy. Treat coverage as incomplete."),
    DocSpec("ccs-conduct-rules-1964-slides", "central_acts/central-civil-services-conduct-rules.pdf",
            "Central Civil Services (Conduct) Rules, 1964 - slide presentation", "CCS Conduct (slides)", "rule",
            "India (Union)", "rule", "Unknown (presentation)", "", index=False,
            note="This file is a slide presentation, not the official rules text. It is registered but excluded from legal evidence. Download the official CCS (Conduct) Rules, 1964 and replace it."),
    DocSpec("ka-police-act-1963", "karnataka_acts/karnataka-police-act-1963.pdf", "Karnataka Police Act, 1963",
            "Karnataka Police Act 1963", "karnataka_act", "Karnataka", "section", "Government of Karnataka (DPAL)",
            "https://dpal.karnataka.gov.in/"),
    DocSpec("ka-education-act-1983", "karnataka_acts/karnataka-education-at-1983.pdf", "Karnataka Education Act, 1983",
            "Karnataka Education Act 1983", "karnataka_act", "Karnataka", "section", "Government of Karnataka (scanned copy, OCR'd)",
            "https://dpal.karnataka.gov.in/", note="Scanned image PDF; OCR text may contain recognition errors."),
    DocSpec("ka-civil-services-gr-rules-1977", "karnataka_acts/karnataka-civil-services-general-recruitment-rules.pdf",
            "Karnataka Civil Services (General Recruitment) Rules, 1977 (amended up to December 2020)",
            "KCS General Recruitment Rules 1977", "rule", "Karnataka", "rule", "DPAR, Government of Karnataka",
            "https://karnataka.gov.in/"),
]
BY_ID = {d.doc_id: d for d in CATALOG}
