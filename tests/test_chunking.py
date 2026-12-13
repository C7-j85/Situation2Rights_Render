import re
from tests.helpers import corpus


def _ws(s): return re.sub(r"\s+", "", s)


def test_children_reconstruct_parent_exactly():
    _, provs, _, chunks, _ = corpus()
    by = {}
    for c in chunks: by.setdefault(c.parent_id, []).append(c)
    for p in provs:
        assert "".join(_ws(c.text) for c in by[p.id]) == _ws(p.text), p.id


def test_parent_child_links_and_metadata():
    _, provs, _, chunks, store = corpus()
    ids = {p.id for p in provs}
    for c in chunks:
        assert c.parent_id in ids and c.doc_id == "constitution-of-india" and c.page_start >= 32 and c.provision_number
        assert c.text == store.provisions[c.parent_id]["text"][c.start:c.end]


def test_child_size_target_mostly_respected():
    *_, chunks, _ = corpus()
    assert sum(c.token_estimate > 450 for c in chunks) / len(chunks) < 0.02


def test_proviso_stays_with_its_clause():
    *_, chunks, _ = corpus()
    with_proviso = [c for c in chunks if c.has_proviso]
    assert with_proviso
    # a chunk never *starts* with an orphaned proviso unless the proviso itself exceeds the size cap
    orphan = [c for c in chunks if c.text.lstrip().startswith("Provided that") and c.token_estimate < 450]
    assert not orphan


def test_article_16_clauses_kept_together():
    *_, chunks, _ = corpus()
    a16 = [c for c in chunks if c.parent_id == "constitution:art:16"]
    assert "4A" in {l for c in a16 for l in c.clauses}
