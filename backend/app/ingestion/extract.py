"""Text extraction per file type. Returns [(page_no, text)]. Scanned pages go through OCR when available."""
import csv
from pathlib import Path

ALLOWED_EXT = {".pdf", ".docx", ".html", ".htm", ".txt", ".csv", ".xlsx"}
MAGIC = {".pdf": b"%PDF", ".docx": b"PK", ".xlsx": b"PK"}


class ExtractionError(Exception):
    pass


def validate_file(path: Path, max_mb: int) -> None:
    ext = path.suffix.lower()
    if ext not in ALLOWED_EXT:
        raise ExtractionError(f"File type {ext or '(none)'} not allowed")
    if path.stat().st_size > max_mb * 1024 * 1024:
        raise ExtractionError(f"File exceeds {max_mb} MB limit")
    magic = MAGIC.get(ext)
    if magic and not path.read_bytes()[:8].startswith(magic):
        raise ExtractionError("File content does not match its extension")


def _ocr_page(page) -> str | None:
    try:
        import pytesseract
        from PIL import Image
        import io
        pix = page.get_pixmap(dpi=200)
        return pytesseract.image_to_string(Image.open(io.BytesIO(pix.tobytes("png"))))
    except Exception:
        return None


def extract(path: Path) -> tuple[list[tuple[int, str]], list[str]]:
    """Returns (pages, warnings)."""
    ext, warnings = path.suffix.lower(), []
    if ext == ".pdf":
        import pymupdf as fitz
        pages = []
        with fitz.open(path) as doc:
            for i, page in enumerate(doc, 1):
                text = page.get_text("text")
                if len(text.strip()) < 30:  # likely scanned
                    ocr = _ocr_page(page)
                    if ocr and ocr.strip():
                        text = ocr
                    else:
                        warnings.append(f"Page {i} has no text layer and OCR was unavailable/failed")
                pages.append((i, text))
        return pages, warnings
    if ext == ".docx":
        import docx
        d = docx.Document(str(path))
        text = "\n".join(p.text for p in d.paragraphs)
        for t in d.tables:
            for row in t.rows:
                text += "\n" + " | ".join(c.text.strip() for c in row.cells)
        return [(1, text)], warnings
    if ext in {".html", ".htm"}:
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(path.read_text(errors="ignore"), "html.parser")
        for t in soup(["script", "style", "noscript"]):
            t.decompose()
        return [(1, soup.get_text("\n"))], warnings
    if ext == ".csv":
        with path.open(newline="", errors="ignore") as f:
            return [(1, "\n".join(" | ".join(r) for r in csv.reader(f)))], warnings
    if ext == ".xlsx":
        import openpyxl
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        pages = []
        for n, ws in enumerate(wb.worksheets, 1):
            rows = [" | ".join("" if c is None else str(c) for c in r) for r in ws.iter_rows(values_only=True)]
            pages.append((n, f"Sheet: {ws.title}\n" + "\n".join(rows)))
        return pages, warnings
    return [(1, path.read_text(errors="ignore"))], warnings
