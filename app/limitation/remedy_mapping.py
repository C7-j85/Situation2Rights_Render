"""Catalogue of remedies the system can name. Informational only: NO limitation period is asserted here.

The constitutional remedies are linked to the Articles that create them so the text can be shown
verbatim from the index. Whether delay matters (laches) must come from a verified judgment source;
until one is indexed the system says so rather than stating a rule.
"""
REMEDIES = [
    {"remedy_id": "constitution-art-32", "name": "Writ petition to the Supreme Court (Article 32)",
     "provision": ("article", "32"), "limitation_rule": None,
     "note": "Article 32 itself, as indexed, states no limitation period. Effect of delay: needs a verified judgment source."},
    {"remedy_id": "constitution-art-226", "name": "Writ petition to a High Court (Article 226)",
     "provision": ("article", "226"), "limitation_rule": None,
     "note": "Article 226 itself, as indexed, states no limitation period. Effect of delay: needs a verified judgment source."},
]
