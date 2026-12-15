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
            "16. Income from house property. Text here.\n"
            "16A. Deduction for health insurance. Text here.\n")
    parents = [c for c in chunk_pages([(1, text)], category="act") if c.is_parent and c.section_number]
    assert [p.section_number for p in parents] == ["14", "15", "16", "16A"]
    assert "Subs. by Act" in parents[0].text   # footnote stays inside the preceding section


def test_real_act_layout_title_above_footer_and_footnotes():
    """Mimics the official print of the Income-tax Act 2025 (title line above number, footer, page-bottom notes)."""
    footer = "Income Tax Department\nMinistry of Finance, Government of India\nDownloaded/Printed on 25/08/2026, 10:41 am from www.incometaxindia.gov.in\nPage 1 of 1\n"
    pages = [
        (1, "CHAPTER I\nPRELIMINARY\nShort title, extent and commencement.\n1. (1) This Act may be called the Act.\n"
            "Definitions.\n2. In this Act, unless the context otherwise requires,\u00ef\u00bf\u00bd\n(1)\ufffd\"accountant\" means a person;\n" + footer),
        (2, "Definition of \"tax year\".\n3. \"tax year\" means the year beginning on 1 April.\n"
            "1. Sub. by the Act No. 4 of 2026, w.e.f. 1-4-2026. Prior to its substitution, clause read as under :\n'old text'\n" + footer),
        (3, "CHAPTER II\nBASIS OF CHARGE\nCharge of Income-tax.\n4 . (1) Income-tax shall be charged.\n"
            "[Special provision for something that is long and wraps over\ntwo lines in the print.]\n5. (1) Text of five.\n"
            "Repealed section.\n6.\n[(1) Text on the next line.]\n" + footer),
    ]
    ps = [c for c in chunk_pages(pages, category="act") if c.is_parent and c.section_number]
    assert [p.section_number for p in ps] == ["1", "2", "3", "4", "5", "6"]
    assert ps[1].heading == "Definitions" and ps[3].chapter == "CHAPTER II BASIS OF CHARGE"
    assert "Special provision for something" in ps[4].heading and "two lines" in ps[4].heading
    assert "Downloaded/Printed" not in " ".join(p.text for p in ps)          # footer removed
    assert "old text" not in ps[2].text and "Prior to its substitution" in ps[2].amendment_ref  # notes kept out of law text
    assert "\ufffd" not in ps[1].text


def test_part_headings_are_not_part_of_section_text():
    footer = "Page 1 of 1\n"
    pages = [(1, "CHAPTER IV\nCOMPUTATION\nHeads of income.\n13. Text of thirteen.\n" + footer),
             (2, "B.\ufffdSalaries\nSalaries.\n14. (1) Text of fourteen.\n" + footer),
             (3, "C.—Income from house property\nIncome chargeable.\n15. (1) Text of fifteen.\nWords.\nMore.\nRates.\n"
                 "Definitions.\n16. Text.\nSome.\nMore.\nAnd.\nSix.\nSeven.\nEight.\nNine.\nTen.\n"
                 "Extra.\n17. Text.\n" + footer)]
    ps = [c for c in chunk_pages(pages, category="act") if c.is_parent and c.section_number]
    assert "Salaries" not in ps[0].text.splitlines()[-1] and "B." not in ps[0].text
    assert "house property" not in ps[1].text
