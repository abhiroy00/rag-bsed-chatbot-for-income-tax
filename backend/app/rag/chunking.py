"""Section-aware chunking with parent (whole section) and child (passage) chunks."""
import re
from dataclasses import dataclass, field

CHAPTER_RE = re.compile(r"^\s*(CHAPTER\s+[IVXLC\d]+(?:-[A-Z])?)\b[\s.:—-]*(.*)$")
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


FOOTER_RE = re.compile(r"^\s*(Income Tax Department|Ministry of Finance, Government of India|"
                       r"Downloaded/Printed on .*|Page \d+ of \d+)\s*$", re.I)
NUMLINE_RE = re.compile(r"^\s*(\d{1,3}[A-Z]{0,4})\s?\.\s+(\S.*)$")      # "15. (1) The following ..."
FOOTNOTE_MARK = re.compile(r"(w\.e\.f\.|Prior to its|by the Act No\.|read as under|\bOmtt\.|\bOmitted\b|\bsub\. for\b|"
                           r"\bSub\. by\b|\bIns\. by\b|\bInserted by\b|\bSubstituted by\b)", re.I)
FOOTNOTE_START = re.compile(r"^\s*\d{1,3}[a-z]?\.\s+\S")
NUMLINE_ANY = re.compile(r"^\s*(\d{1,3}[A-Z]{0,4})\s?\.\s*(.*)$")           # also a bare "169."


def _title_like(l: str) -> bool:
    l = l.strip()
    return (3 <= len(l) <= 300 and (l[0].isupper() or l[0] in '["') and not l.startswith("(")
            and l[-1] not in ";,:—–" and not FOOTNOTE_MARK.search(l) and not CHAPTER_RE.match(l)
            and not NUMLINE_ANY.match(l))


def _title_from(lines: list[str]) -> tuple[str | None, int]:
    """Title is the (one or two) non-empty lines directly above a section's number line.
    Returns (title, number of trailing lines to remove from the previous body)."""
    j = len(lines) - 1
    while j >= 0 and not lines[j].strip():
        j -= 1
    if j < 0:
        return None, 0
    last = lines[j].strip()
    # wrapped title: previous line is an unfinished title-like line, last line is its (possibly lowercase) tail
    if j >= 1 and re.search(r"[.\]]$", last) and len(last) <= 200 and not FOOTNOTE_MARK.search(last) \
            and _title_like(lines[j - 1]):
        prev = lines[j - 1].strip()
        if (prev[-1].isalnum() or prev[-1] in ")'") and len(prev) >= 50:
            return prev + " " + last, len(lines) - j + 1
    if _title_like(last):
        return last, len(lines) - j
    return None, 0


PART_RE = re.compile(r"^\s*[A-Z]{1,2}\.\s?(?:[—–-]\s*|\s+)[A-Z]\S.{0,140}$")   # "B.—Salaries" Part heading
PART_DASH_RE = re.compile(r"^\s*(?:[A-Z]{1,2}|\d{1,2})\s?\.\s?[—–-]\s*[A-Z]\S.{0,140}$")   # unambiguous form, any position
SCHEDULE_RE = re.compile(r"^\s*\[?(SCHEDULE\s+[IVXLC]+)\s*$")
MAX_JUMP = 15  # section numbers ascend; a bigger jump is almost certainly a stray list item


def _clean(text: str) -> list[str]:
    text = text.replace("\ufffd", " ").replace("\u00a0", " ")
    return [l.rstrip() for l in text.splitlines() if not FOOTER_RE.match(l)]


def _is_title(l: str) -> bool:
    l = l.strip()
    return (3 <= len(l) <= 300 and l.endswith(".") and (l[0].isupper() or l[0] == '"') and not l.startswith("(")
            and not FOOTNOTE_MARK.search(l) and not CHAPTER_RE.match(l) and not NUMLINE_RE.match(l))


def _split_num(n: str) -> tuple[int, str]:
    m = re.match(r"(\d+)([A-Z]*)", n)
    return int(m.group(1)), m.group(2)


def chunk_pages(pages: list[tuple[int, str]], *, category: str, child_chars: int = 1200,
                overlap: int = 150) -> list[Chunk]:
    """Build parent chunks per section, rule, or guidance page and overlapping child passages.

    Two heading styles are supported and auto-detected per document:
      * title-above  (official Income-tax Act 2025 print):   "Salaries."  /  "15. (1) The following ..."
      * inline       (1961-style, synthetic):                "80C. Deduction in respect of ..."
    Footers are removed; amendment footnotes at page bottoms are kept out of the legal text and recorded as
    the section's amendment_ref."""
    if category == "guidance":
        chunks = []
        for i, (page_no, text) in enumerate(pages):
            body = "\n".join(_clean(text)).strip()
            if not body:
                continue
            key = f"p{i}"
            chunks.append(Chunk(text=body, is_parent=True, key=key, page_number=page_no))
            for j, piece in enumerate(_split(body, child_chars, overlap)):
                chunks.append(Chunk(text=piece, parent_key=key, key=f"{key}c{j}", page_number=page_no))
        return chunks

    is_rules = category == "rules"
    structured = category in {"act", "rules", "finance_act"}

    # flatten: (page_no, line, page_start_flag)
    flat: list[tuple[int, str, bool]] = []
    for page_no, text in pages:
        for k, l in enumerate(_clean(text)):
            flat.append((page_no, l, k == 0))

    def title_above(i: int) -> bool:
        return (i + 1 < len(flat) and _is_title(flat[i][1]) and NUMLINE_RE.match(flat[i + 1][1]) is not None
                and not FOOTNOTE_MARK.search(NUMLINE_RE.match(flat[i + 1][1]).group(2)[:90]))

    head_re = RULE_RE if is_rules else SECTION_RE
    count_b = sum(1 for i in range(len(flat)) if title_above(i)) if structured else 0
    count_a = sum(1 for _, l, _s in flat if (m := head_re.match(l)) and len(m.group(2)) > 3 and m.group(2)[0].isupper()) \
        if structured else 0
    style_b = structured and count_b >= 3 and count_b >= count_a

    units: list[dict] = []
    chapter, last_int, last_suffix, in_schedules, in_notes = None, 0, "", False, False
    cur = {"num": None, "heading": "", "lines": [], "notes": [], "page": pages[0][0] if pages else None, "chapter": None}

    def flush():
        if "".join(cur["lines"]).strip():
            units.append({**cur, "lines": list(cur["lines"]), "notes": list(cur["notes"])})

    def start(num, heading, page):
        nonlocal cur, last_int, last_suffix
        flush()
        last_int, last_suffix = _split_num(num)
        cur = {"num": num, "heading": heading, "lines": [], "notes": [], "page": page, "chapter": chapter}

    def acceptable(num: str) -> bool:
        n, suf = _split_num(num)
        return last_int <= n <= last_int + MAX_JUMP and not (n == last_int and suf <= last_suffix and last_int)

    i = 0
    while i < len(flat):
        page_no, line, page_start = flat[i]
        if page_start:
            in_notes = False
        if structured:
            cm = CHAPTER_RE.match(line)
            if cm and not in_schedules:
                name = (cm.group(1) + (" " + cm.group(2) if cm.group(2) else "")).strip()
                if not cm.group(2) and i + 1 < len(flat) and flat[i + 1][1].strip().isupper() and len(flat[i + 1][1]) < 120:
                    name += " " + flat[i + 1][1].strip(); i += 1
                chapter = name
                i += 1; continue
            sm = SCHEDULE_RE.match(line)
            if sm and not in_schedules and last_int > 50:
                in_schedules = True
                flush(); cur = {"num": None, "heading": sm.group(1), "lines": [line], "notes": [], "page": page_no,
                                "chapter": "SCHEDULES"}
                i += 1; continue
            if sm and in_schedules:
                flush(); cur = {"num": None, "heading": sm.group(1), "lines": [line], "notes": [], "page": page_no,
                                "chapter": "SCHEDULES"}
                i += 1; continue
        # ---- Part headings ("B.—Salaries") open a page; they are structure, not legal text
        if structured and style_b and not in_schedules and (PART_DASH_RE.match(line) or
                                                           (page_start and PART_RE.match(line) and not NUMLINE_ANY.match(line))):
            i += 1; continue
        # ---- section / rule heading detection
        if structured and not in_schedules:
            if style_b:
                nm = NUMLINE_ANY.match(line)
                if nm and not FOOTNOTE_MARK.search(nm.group(2)[:90]):
                    num = nm.group(1)
                    n, suf = _split_num(num)
                    strict = (n == last_int + 1 and suf == "") or (n == last_int and last_int and suf > last_suffix)
                    bare_ok = True
                    if not nm.group(2).strip():  # bare "169." : real sections continue with "(1)"/"[(1)"; table rows do not
                        nxt = next((flat[k][1].strip() for k in range(i + 1, min(i + 4, len(flat))) if flat[k][1].strip()), "")
                        bare_ok = nxt[:1] in "([" and nxt != ""
                    inline_ok = re.match(r"^[^.]{3,200}\.\s?[—–-]", nm.group(2)) is not None
                    if acceptable(num) and bare_ok:
                        title, popped = _title_from(cur["lines"])
                        tier1 = title is not None and title.rstrip("]").endswith(".")
                        if (strict and (title is not None or inline_ok)) or tier1:
                            if title is None:  # inline heading: "428. Fee for default.—Without prejudice ..."
                                title = re.split(r"[.—]", nm.group(2), maxsplit=1)[0][:200]
                            else:
                                del cur["lines"][len(cur["lines"]) - popped:]
                            start(num.upper(), title.strip("[] ."), page_no)
                            cur["lines"].append(line); in_notes = False
                            i += 1; continue
            else:
                hm = (RULE_RE if is_rules else SECTION_RE).match(line)
                if hm and len(hm.group(2)) > 3 and hm.group(2)[0].isupper() and not NOT_HEADING.match(hm.group(2)) \
                        and acceptable(hm.group(1)):
                    start(hm.group(1).upper(), hm.group(2).strip(" .—-"), page_no)
                    cur["lines"].append(line)
                    i += 1; continue
        # ---- footnote handling (style b documents): page-bottom amendment notes stay out of the legal text
        if style_b and not in_schedules:
            if FOOTNOTE_START.match(line) and FOOTNOTE_MARK.search(line) or \
                    (page_start and FOOTNOTE_MARK.search(line) and not line[:1].isupper() and not line[:1].isdigit()):
                in_notes = True
            if in_notes:
                cur["notes"].append(line.strip()); i += 1; continue
        cur["lines"].append(line)
        i += 1
    flush()

    chunks: list[Chunk] = []
    for k, u in enumerate(units):
        body = "\n".join(u["lines"]).strip()
        if not body:
            continue
        amend = " | ".join(u["notes"])[:290] if u["notes"] else None
        if not amend:
            m = AMEND_RE.search(body)
            amend = m.group(0)[:290] if m else None
        key = f"p{k}"
        kw = dict(chapter=u["chapter"], heading=u["heading"], page_number=u["page"], amendment_ref=amend)
        if is_rules:
            kw["rule_number"] = u["num"]
        else:
            kw["section_number"] = u["num"]
        chunks.append(Chunk(text=body, is_parent=True, key=key, **kw))
        for j, piece in enumerate(_split(body, child_chars, overlap)):
            prefix = f"[{u['num'] or ''} {u['heading']}] ".strip() + " " if u["num"] else \
                (f"[{u['heading']}] " if u["heading"] else "")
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
