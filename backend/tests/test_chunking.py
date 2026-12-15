from app.rag.chunking import chunk_pages
from tests.conftest import SYNTH_ACT_2025


def test_sections_chapters_and_parents():
    ch = chunk_pages([(1, SYNTH_ACT_2025)], category="act")
    parents = [c for c in ch if c.is_parent and c.section_number]
    assert [p.section_number for p in parents] == ["1", "2", "3"]
    assert parents[1].chapter.startswith("CHAPTER II")
    kids = [c for c in ch if not c.is_parent]
    assert all(k.parent_key for k in kids)


def test_long_section_is_split_with_overlap():
    body = "2. Long heading here.\n" + ("Sentence about the tax. " * 200)
    ch = chunk_pages([(1, body)], category="act", child_chars=500, overlap=50)
    assert len([c for c in ch if not c.is_parent]) > 5


def test_rules_use_rule_numbers():
    ch = chunk_pages([(1, "11U. Valuation of unquoted shares.\nText.")], category="rules")
    assert ch[0].rule_number == "11U" and ch[0].section_number is None


def test_amendment_reference_detected():
    ch = chunk_pages([(1, "5. Heading text.\nSubs. by Finance Act, 2024, w.e.f. 1-4-2024.")], category="act")
    assert ch[0].amendment_ref


def test_footnotes_and_restarted_numbering_are_not_sections():
    text = ("CHAPTER IV HEADS OF INCOME\n"
            "14. Heads of income. The following heads apply.\n"
            "1. Subs. by Act 23 of 2012, s. 5, for \"old words\" (w.e.f. 1-4-2013).\n"
            "15. Salaries. The following income is chargeable.\n"
            "2. Provided that nothing in this applies.\n"
            "80C. Deduction in respect of savings. Text here.\n"
            "80D. Deduction for health insurance. Text here.\n")
    parents = [c for c in chunk_pages([(1, text)], category="act") if c.is_parent and c.section_number]
    assert [p.section_number for p in parents] == ["14", "15", "80C", "80D"]
    assert "Subs. by Act" in parents[0].text   # footnote stays inside the preceding section
