"""Allow-listed official sources and the catalogue of documents the collector should look for.

IMPORTANT: no direct download URLs are hard-coded here. They could not be verified in the build
environment (no internet), and a guessed URL would risk recording a wrong document. Entries carry
only an official *discovery* page; a verified direct URL can be supplied with
``python -m app.rag.ingestion --set-url KEY URL`` once confirmed.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import urlparse

ALLOWED_DOMAINS: dict[str, str] = {
    "legislative.gov.in": "Legislative Department, Ministry of Law and Justice, Government of India",
    "www.legislative.gov.in": "Legislative Department, Ministry of Law and Justice, Government of India",
    "www.indiacode.nic.in": "India Code (Legislative Department, Government of India)",
    "indiacode.nic.in": "India Code (Legislative Department, Government of India)",
    "www.sci.gov.in": "Supreme Court of India",
    "sci.gov.in": "Supreme Court of India",
    "scr.sci.gov.in": "Supreme Court of India - e-SCR",
    "karnatakajudiciary.kar.nic.in": "High Court of Karnataka",
    "karnataka.gov.in": "Government of Karnataka",
    "www.karnataka.gov.in": "Government of Karnataka",
    "dpal.karnataka.gov.in": "Dept. of Parliamentary Affairs and Legislation, Karnataka",
}


def is_allowed_url(url: str) -> bool:
    p = urlparse(url)
    return p.scheme in ("https", "http") and (p.hostname or "").lower() in ALLOWED_DOMAINS


def authority_for(url: str) -> str:
    return ALLOWED_DOMAINS.get((urlparse(url).hostname or "").lower(), "")


@dataclass
class SourceTarget:
    key: str
    title: str
    doc_type: str                 # central_act | karnataka_act | rule | notification | judgment
    jurisdiction: str
    category: str
    discovery_url: str            # official page where the document is expected to be found
    must_match: list[str]         # phrases the link text must contain (all) before auto-download
    direct_url: str | None = None
    notes: str = ""


TARGETS: list[SourceTarget] = [
    SourceTarget("rte-act-2009", "Right of Children to Free and Compulsory Education Act, 2009", "central_act",
                 "India (Union)", "Education", "https://www.indiacode.nic.in/",
                 ["right of children to free and compulsory education"]),
    SourceTarget("bnss-2023", "Bharatiya Nagarik Suraksha Sanhita, 2023", "central_act", "India (Union)",
                 "Arrest and personal liberty", "https://www.indiacode.nic.in/",
                 ["bharatiya nagarik suraksha sanhita"]),
    SourceTarget("pcr-act-1955", "Protection of Civil Rights Act, 1955", "central_act", "India (Union)",
                 "Equality and discrimination", "https://www.indiacode.nic.in/", ["protection of civil rights act"]),
    SourceTarget("sc-st-poa-1989", "Scheduled Castes and Scheduled Tribes (Prevention of Atrocities) Act, 1989",
                 "central_act", "India (Union)", "Equality and discrimination", "https://www.indiacode.nic.in/",
                 ["prevention of atrocities"]),
    SourceTarget("ka-education-act", "Karnataka Education Act, 1983 (to be confirmed)", "karnataka_act", "Karnataka",
                 "Karnataka education legislation", "https://dpal.karnataka.gov.in/",
                 ["karnataka education act"], notes="Exact Act title/year must be confirmed from the official site."),
    SourceTarget("ka-police-act", "Karnataka Police Act, 1963 (to be confirmed)", "karnataka_act", "Karnataka",
                 "Karnataka police legislation", "https://dpal.karnataka.gov.in/", ["karnataka police act"],
                 notes="Exact Act title/year must be confirmed from the official site."),
    SourceTarget("ka-civil-services-rules", "Karnataka public employment / recruitment rules (to be identified)",
                 "rule", "Karnataka", "Public employment", "https://karnataka.gov.in/",
                 ["karnataka civil services"], notes="Specific rules for the employment scenario still to be selected."),
    SourceTarget("public-employment-central", "Central public-employment Acts/rules (to be identified)", "rule",
                 "India (Union)", "Public employment", "https://www.legislative.gov.in/documents",
                 ["central civil services"], notes="Specific instruments still to be selected."),
]
