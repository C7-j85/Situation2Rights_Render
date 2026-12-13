from tests.helpers import corpus


def test_all_pages_extracted_with_page_numbers():
    pages, *_ = corpus()
    assert len(pages) == 402 and [p.page for p in pages] == list(range(1, 403))
    assert all(p.body.strip() for p in pages)


def test_footnotes_separated_not_discarded():
    pages, *_ = corpus()
    p41 = pages[40]
    assert p41.footnotes and "Amendment" in " ".join(p41.footnotes)
    assert "Subs. by the Constitution" not in p41.body


def test_articles_detected_against_contents():
    _, provs, report, *_ = corpus()
    assert report.contents_articles >= 500 and not report.missing_articles
    assert report.parsed_articles + len(report.absent_omitted) == report.contents_articles
    ids = {p.id for p in provs}
    for n in ("14", "19", "21", "21A", "22", "32", "226", "371J"):
        assert f"constitution:art:{n}" in ids


def test_article_content_and_page_reference():
    _, provs, *_ = corpus()
    by = {p.id: p for p in provs}
    a21a = by["constitution:art:21A"]
    assert "free and compulsory education" in a21a.text and a21a.part_no == "III" and a21a.page_start == 42
    assert "equal protection of the laws" in by["constitution:art:14"].text
    assert by["constitution:art:12"].part_no == "III"
    assert by["constitution:art:394"].part_no == "XXII"


def test_schedules_and_preamble_present():
    _, provs, report, *_ = corpus()
    assert len([p for p in provs if p.kind == "schedule"]) == 12 and report.preamble_found


def test_omitted_article_flagged():
    _, provs, *_ = corpus()
    assert {p.id: p for p in provs}["constitution:art:31"].status == "omitted"
