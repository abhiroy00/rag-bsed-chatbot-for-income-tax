"""CLI: audit chunking on a real PDF, and optionally ingest it.

  python scripts_ingest.py audit  <file.pdf> --category act            # no DB writes; prints chunking report
  python scripts_ingest.py ingest <file.pdf> --title "Income-tax Act, 2025" --category act \
        --act "Income-tax Act, 2025" --source-url https://www.incometaxindia.gov.in/en/income-tax-act-202511 \
        --effective-from 2026-04-01 [--approve]
"""
import argparse
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

from app.ingestion.extract import extract
from app.rag.chunking import chunk_pages


def audit(path: Path, category: str):
    pages, warnings = extract(path)
    chunks = chunk_pages(pages, category=category)
    parents = [c for c in chunks if c.is_parent]
    nums = [p.section_number or p.rule_number for p in parents]
    print(f"pages={len(pages)} chars={sum(len(t) for _, t in pages)} parents={len(parents)} children={len(chunks)-len(parents)}")
    print(f"pages with no text: {[n for n, t in pages if len(t.strip()) < 30][:20]}  warnings={len(warnings)}")
    print(f"unnumbered units: {sum(1 for n in nums if not n)}  chapters detected: {len({p.chapter for p in parents if p.chapter})}")
    dup = [k for k, v in Counter(nums).items() if k and v > 1]
    print(f"duplicate section numbers (possible false positives / repeated headings): {dup[:25]}")
    # gaps in the numeric sequence suggest missed headings
    ints = sorted({int(re.match(r"\d+", n).group()) for n in nums if n and re.match(r"\d+", n)})
    gaps = [i for i in range(ints[0], ints[-1]) if i not in set(ints)] if ints else []
    print(f"section range {ints[:1]}..{ints[-1:]}  missing integers: {len(gaps)} {gaps[:40]}")
    sizes = sorted(len(p.text) for p in parents)
    if sizes:
        print(f"parent size chars: min={sizes[0]} median={sizes[len(sizes)//2]} max={sizes[-1]}")
    print("\nSample (first 15 parents):")
    for p in parents[:15]:
        print(f"  p{p.page_number} | {p.chapter or '-'} | {p.section_number or p.rule_number} | {p.heading[:70]}")
    return chunks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["audit", "ingest"])
    ap.add_argument("file", type=Path)
    ap.add_argument("--category", default="act")
    ap.add_argument("--title"); ap.add_argument("--act"); ap.add_argument("--source-url")
    ap.add_argument("--source-name", default="manual upload")
    ap.add_argument("--effective-from", type=date.fromisoformat); ap.add_argument("--tax-year")
    ap.add_argument("--approve", action="store_true", help="mark as human-verified (only after you reviewed the audit)")
    a = ap.parse_args()
    if a.cmd == "audit":
        audit(a.file, a.category); return
    from app.db import Base, SessionLocal, engine
    from app.deps import get_store
    from app.ingestion.pipeline import ingest_file, set_status
    from app.models import VerificationStatus
    Base.metadata.create_all(engine)
    db = SessionLocal()
    v = ingest_file(db, get_store(), a.file, title=a.title or a.file.stem, category=a.category, act_name=a.act,
                    source_name=a.source_name, source_url=a.source_url, effective_from=a.effective_from,
                    tax_year=a.tax_year)
    count_label = "pages" if a.category == "guidance" else "sections"
    print(f"ingested version={v.id} {count_label}={v.indexed_sections} status={v.status.value}")
    if a.approve:
        set_status(db, v.id, VerificationStatus.APPROVED); print("approved")


if __name__ == "__main__":
    sys.exit(main())
