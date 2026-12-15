"""Section-aware chunking with parent (whole section) and child (passage) chunks."""
import re
from dataclasses import dataclass, field

CHAPTER_RE = re.compile(r"^\s*(CHAPTER\s+[IVXLC\d]+[A-Z]?)\b[\s.:—-]*(.*)$", re.I)
# "80C. Deduction in respect of..." / "194J.—Fees for ..." / "123. (1) ..."
SECTION_RE = re.compile(r"^\s*(\d{1,3}[A-Z]{0,4})\s*\.\s*[—–-]?\s*(.{0,200})$")
RULE_RE = re.compile(r"^\s*(?:Rule\s+)?(\d{1,3}[A-Z]{0,3})\s*[.\-—–]\s*(.{0,200})$")
# lines that look like "12. Xxxx" but are footnotes / sub-items, not section headings
NOT_HEADING = re.compile(r"^(Subs\.|Ins\.|Omitted|Rep\.|Added|Substituted|Inserted|Provided|Explanation|Vide|See\b|The words|The figures|"
                         r"Clause|Sub-section|Section\s+\d|Act\s+\d+|w\.e\.f)", re.I)
AMEND_RE = re.compile(r"(Subs\.|Ins\.|Omitted|Finance Act,?\s*\d{4}|w\.e\.f\.?\s*[\d./-]+|notification no\.?\s*[\w/. -]+)", re.I)


@dataclass
class Chunk:
    text: str
    is_parent: bool = False
    parent_key: str | None = None
    key: str = ""
    section_number: str | None = None
    rule_number: str | None = None
    chapter: str | None = None
    heading: str = ""
    page_number: int | None = None
    amendment_ref: str | None = None


def chunk_pages(pages: list[tuple[int, str]], *, category: str, child_chars: int = 1200,
                overlap: int = 150) -> list[Chunk]:
    """pages: [(page_no, text)]. Produces parent chunks per section/rule + overlapping child chunks."""
    is_rules = category == "rules"
    head_re = RULE_RE if is_rules else SECTION_RE
    structured = category in {"act", "rules", "finance_act"}

    units: list[dict] = []  # sections/rules in order
    chapter = None
    last_int = 0   # section numbers ascend through an Act; a lower number is a footnote/schedule item
    cur = {"num": None, "heading": "", "lines": [], "page": pages[0][0] if pages else None, "chapter": None}

    def flush():
        if "".join(cur["lines"]).strip():
            units.append({**cur, "lines": list(cur["lines"])})

    for page_no, text in pages:
        for line in text.splitlines():
            cm = CHAPTER_RE.match(line) if structured else None
            if cm:
                chapter = (cm.group(1) + (" " + cm.group(2) if cm.group(2) else "")).strip()
                continue
            hm = head_re.match(line) if structured else None
            # a numbered heading must look like a heading (short remainder, starts uppercase), not "1. text in list"
            if hm and structured and len(hm.group(2)) > 3 and hm.group(2)[0].isupper() \
                    and not NOT_HEADING.match(hm.group(2)) and int(re.match(r"\d+", hm.group(1)).group()) >= last_int:
                last_int = int(re.match(r"\d+", hm.group(1)).group())
                flush()
                cur = {"num": hm.group(1).upper(), "heading": hm.group(2).strip(" .—-"),
                       "lines": [line], "page": page_no, "chapter": chapter}
            else:
                cur["lines"].append(line)
    flush()

    chunks: list[Chunk] = []
    for i, u in enumerate(units):
        body = "\n".join(u["lines"]).strip()
        if not body:
            continue
        amend = AMEND_RE.search(body)
        key = f"p{i}"
        kw = dict(chapter=u["chapter"], heading=u["heading"], page_number=u["page"],
                  amendment_ref=amend.group(0)[:290] if amend else None)
        if is_rules:
            kw["rule_number"] = u["num"]
        else:
            kw["section_number"] = u["num"]
        chunks.append(Chunk(text=body, is_parent=True, key=key, **kw))
        for j, piece in enumerate(_split(body, child_chars, overlap)):
            prefix = f"[{u['num'] or ''} {u['heading']}] ".strip() + " " if u["num"] else ""
            chunks.append(Chunk(text=prefix + piece, parent_key=key, key=f"{key}c{j}", **kw))
    return chunks


def _split(text: str, size: int, overlap: int) -> list[str]:
    if len(text) <= size:
        return [text]
    out, start = [], 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):  # prefer breaking at sentence/line boundary
            cut = max(text.rfind("\n", start, end), text.rfind(". ", start, end))
            if cut > start + size // 2:
                end = cut + 1
        out.append(text[start:end].strip())
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return [o for o in out if o]
