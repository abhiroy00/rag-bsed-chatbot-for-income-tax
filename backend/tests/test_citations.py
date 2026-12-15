from app.rag.citations import validate, sanitize

SRC = [{"marker": "S1", "section": "2", "label": "Section 2", "text": "Charge of tax under section 2."}]


def test_valid_citation():
    r = validate("Charged under section 2 [S1].", SRC)
    assert r["ok"]


def test_fabricated_marker_removed():
    r = validate("See [S1] and [S9].", SRC)
    assert r["invalid_markers"] == ["S9"]
    assert "[S9]" not in sanitize("See [S1] and [S9].", r)


def test_unsupported_section_flagged():
    r = validate("Under section 999 [S1] it applies.", SRC)
    assert r["unsupported_sections"] == ["999"] and not r["ok"]
    assert "could not be verified" in sanitize("Under section 999 [S1]", r)


def test_uncited_answer_flagged():
    r = validate("No markers here.", SRC)
    assert r["uncited"] and "no source citations" in sanitize("No markers here.", r)
