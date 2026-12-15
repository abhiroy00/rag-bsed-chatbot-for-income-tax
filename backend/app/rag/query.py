"""Query understanding: language, category, tax year, applicable Act, section/rule extraction.

Deterministic on purpose: legal applicability (which Act / which year) must not depend on an LLM guess.
The Income-tax Act, 2025 applies from 1 April 2026 (tax year 2026-27 onward); earlier periods fall under
the Income-tax Act, 1961 (assessment-year terminology).
"""
import re
from dataclasses import dataclass, field
from datetime import date

ACT_2025 = "Income-tax Act, 2025"
ACT_1961 = "Income-tax Act, 1961"
NEW_ACT_START = date(2026, 4, 1)

CATEGORIES = {
    "Old vs New Act Comparison": ["old act", "new act", "1961 vs", "compare", "comparison", "corresponding section", "equivalent section"],
    "TDS / TCS": ["tds", "tcs", "deduct at source", "collected at source", "194", "form 26as"],
    "Capital Gains": ["capital gain", "ltcg", "stcg", "indexation", "sale of shares", "sale of property"],
    "Salary Income": ["salary", "hra", "perquisite", "gratuity", "leave encashment", "standard deduction", "pension"],
    "House Property": ["house property", "rental income", "let out", "self occupied", "home loan interest"],
    "Business / Professional Income": ["business income", "profession", "presumptive", "44ad", "44ada", "depreciation", "turnover"],
    "Deductions": ["deduction", "80c", "80d", "80g", "chapter vi-a"],
    "Exemptions": ["exempt", "exemption", "not included in total income"],
    "ITR Filing": ["itr", "return filing", "file return", "due date", "belated", "revised return"],
    "Tax Calculation": ["how much tax", "calculate", "kitna tax", "tax liability", "tax payable", "slab", "rebate", "surcharge"],
    "CBDT Notifications": ["notification", "notified"],
    "Tax Compliance": ["penalty", "interest", "scrutiny", "assessment", "notice", "audit", "compliance", "prosecution"],
    "Income Tax Rules": ["rule ", "rules"],
    "Historical Tax Law": ["assessment year", "ay 20", "before 2026", "earlier", "previous act", "1961"],
    "Income Tax Act Research": ["section", "act", "provision"],
}

HINGLISH = {"me", "mein", "kitna", "lagega", "kya", "hai", "hota", "ka", "ki", "ke", "par", "pe", "mujhe", "kaise",
            "kab", "nahi", "chahiye", "kar", "karna", "tax", "wala", "agar", "to", "bhi", "se", "ko", "hain", "liye"}


@dataclass
class QueryAnalysis:
    original: str
    language: str = "en"                      # en | hi | hinglish
    category: str = "Income Tax Act Research"
    tax_year: str | None = None               # "2026-27"
    assessment_year: str | None = None        # 1961-Act terminology, "2025-26"
    transaction_date: date | None = None
    act: str | None = None                    # ACT_2025 | ACT_1961 | None (undetermined)
    sections: list[str] = field(default_factory=list)
    rules: list[str] = field(default_factory=list)
    needs_clarification: str | None = None
    wants_comparison: bool = False


def detect_language(text: str) -> str:
    dev = sum(1 for c in text if "\u0900" <= c <= "\u097f")
    letters = sum(1 for c in text if c.isalpha()) or 1
    if dev / letters > 0.3:
        return "hi"
    words = re.findall(r"[a-z]+", text.lower())
    hits = sum(1 for w in words if w in HINGLISH - {"tax", "to", "me"})
    return "hinglish" if hits >= 2 else "en"


def classify(text: str) -> str:
    t = text.lower()
    best, best_n = "Income Tax Act Research", 0
    for cat, kws in CATEGORIES.items():
        n = sum(1 for k in kws if k in t)
        if n > best_n:
            best, best_n = cat, n
    return best


_YEAR = re.compile(r"\b(20\d{2})\s*[-–/]\s*(\d{2}|20\d{2})\b")
_SECTION = re.compile(r"\b(?:section|sec\.?|s\.|u/s|धारा)\s*(\d{1,3}[A-Z]{0,4}(?:\(\w+\))*)", re.I)
_RULE = re.compile(r"\brule\s*(\d{1,3}[A-Z]{0,3})\b", re.I)
_DATE = re.compile(r"\b(\d{1,2})[/-](\d{1,2})[/-](20\d{2})\b")


def _norm_year(a: str, b: str) -> str:
    start = int(a)
    return f"{start}-{str(start + 1)[-2:]}"


def analyze(text: str, *, selected_tax_year: str | None = None, today: date | None = None) -> QueryAnalysis:
    today = today or date.today()
    qa = QueryAnalysis(original=text, language=detect_language(text), category=classify(text))
    low = text.lower()
    qa.sections = list(dict.fromkeys(m.group(1).upper() for m in _SECTION.finditer(text)))
    qa.rules = list(dict.fromkeys(m.group(1).upper() for m in _RULE.finditer(text)))
    qa.wants_comparison = qa.category == "Old vs New Act Comparison"

    m = _DATE.search(text)
    if m:
        try:
            qa.transaction_date = date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        except ValueError:
            pass

    ym = _YEAR.search(text)
    is_ay = bool(re.search(r"\b(ay|a\.y\.|assessment year)\b", low))
    if ym:
        y = _norm_year(ym.group(1), ym.group(2))
        if is_ay:
            qa.assessment_year = y
        else:
            qa.tax_year = y
    elif selected_tax_year:
        qa.tax_year = selected_tax_year

    mentions_1961 = "1961" in low or "old act" in low
    mentions_2025 = "2025" in low and "act" in low or "new act" in low

    # Applicable Act determination
    if qa.assessment_year or (qa.transaction_date and qa.transaction_date < NEW_ACT_START):
        qa.act = ACT_1961
    elif qa.tax_year:
        start = int(qa.tax_year[:4])
        qa.act = ACT_2025 if start >= 2026 else ACT_1961
    elif qa.transaction_date and qa.transaction_date >= NEW_ACT_START:
        qa.act = ACT_2025
    elif mentions_1961 and not mentions_2025:
        qa.act = ACT_1961
    elif mentions_2025 and not mentions_1961:
        qa.act = ACT_2025

    if qa.wants_comparison:
        qa.act = None  # comparison deliberately spans both Acts

    # Ask instead of guessing when the answer is year-dependent and year is unknown.
    year_sensitive = qa.category in {"Tax Calculation", "TDS / TCS", "Capital Gains", "Deductions", "Salary Income",
                                     "ITR Filing", "House Property", "Business / Professional Income", "Exemptions"}
    if qa.act is None and not qa.wants_comparison and year_sensitive and not qa.sections:
        qa.needs_clarification = (
            "Which tax year (or assessment year / transaction date) does this relate to? "
            "Income earned or transactions before 1 April 2026 fall under the Income-tax Act, 1961, "
            "while tax year 2026-27 onwards falls under the Income-tax Act, 2025.")
    return qa
