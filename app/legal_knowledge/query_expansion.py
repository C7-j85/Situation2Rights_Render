"""Retrieval-only query expansion (NOT legal claims): maps everyday topics to legal vocabulary so
BM25 / dense search can reach the right provisions. Terms are search hints; they are never shown as law."""
EXPANSIONS: dict[str, str] = {
    "education": "free and compulsory education children admission school elementary fee capitation fee screening procedure",
    "public employment": "public employment equality of opportunity appointment removal dismissal services under the State recruitment",
    "arrest": "arrest grounds of arrest informed produced before magistrate custody detention preventive detention police",
    "assembly": "freedom of speech and expression assemble peaceably without arms public order restrictions",
    "expression": "freedom of speech and expression reasonable restrictions public order defamation",
    "discrimination": "discrimination untouchability religion race caste sex place of birth access to shops public places atrocities",
    "private employment": "termination of employment employer conditions of service equality",
    "police": "police officer duties powers arrest search station complaint",
    "life and liberty": "protection of life and personal liberty procedure established by law",
}
KEYWORD_TAGS: dict[str, list[str]] = {
    "education": ["school", "admission", "education", "college", "student", "fees", "tuition"],
    "public employment": ["government job", "appointment letter", "appointment", "government department", "recruitment", "civil service", "cancelled my appointment", "government employee", "dismissed from service"],
    "arrest": ["arrest", "detained", "custody", "lock-up", "remand", "taken to the police station"],
    "assembly": ["protest", "rally", "assembly", "gathering", "demonstration", "procession"],
    "expression": ["post", "speech", "opinion", "social media", "publish", "express"],
    "discrimination": ["caste", "untouchab", "discriminat", "scheduled caste", "scheduled tribe", "religion", "denied entry"],
    "private employment": ["private employer", "private company", "my employer", "terminated", "laid off"],
    "police": ["police", "fir", "complaint", "station house"],
}


def tags_from_text(text: str) -> list[str]:
    t = text.lower()
    return [tag for tag, kws in KEYWORD_TAGS.items() if any(k in t for k in kws)]


def expand(tags: list[str]) -> list[str]:
    return [EXPANSIONS[t] for t in tags if t in EXPANSIONS]
