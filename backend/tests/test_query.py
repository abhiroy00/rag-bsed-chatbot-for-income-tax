from datetime import date
from app.rag.query import analyze, detect_language, ACT_1961, ACT_2025


def test_language_detection():
    assert detect_language("What is the deduction limit?") == "en"
    assert detect_language("Income tax me salary par kitna tax lagega?") == "hinglish"
    assert detect_language("वेतन पर कितना कर लगेगा") == "hi"


def test_act_from_tax_year():
    assert analyze("TDS rate for tax year 2026-27").act == ACT_2025
    assert analyze("TDS rate for tax year 2025-26").act == ACT_1961


def test_assessment_year_means_1961():
    qa = analyze("deduction for AY 2025-26 under section 80C")
    assert qa.act == ACT_1961 and qa.assessment_year == "2025-26" and qa.sections == ["80C"]


def test_transaction_date_boundary():
    assert analyze("sold shares on 31/03/2026, capital gains?").act == ACT_1961
    assert analyze("sold shares on 01/04/2026, capital gains?").act == ACT_2025


def test_missing_year_asks_clarification():
    qa = analyze("how much tax on my salary income?")
    assert qa.act is None and qa.needs_clarification


def test_explicit_section_does_not_force_clarification():
    assert analyze("explain section 194J TDS").needs_clarification is None


def test_selected_year_used():
    qa = analyze("how much tax on my salary income?", selected_tax_year="2026-27")
    assert qa.act == ACT_2025 and not qa.needs_clarification


def test_comparison_spans_both_acts():
    qa = analyze("compare old act and new act for house property")
    assert qa.wants_comparison and qa.act is None and not qa.needs_clarification


def test_classification():
    assert analyze("TDS on contractor payments under section 194C").category == "TDS / TCS"
    assert analyze("long term capital gain on shares").category == "Capital Gains"
