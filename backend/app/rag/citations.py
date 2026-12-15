"""Citation validation: every [Sn] must exist; section numbers claimed in the answer must appear in the sources."""
import re

MARK = re.compile(r"\[S(\d+)\]")
SEC = re.compile(r"\b(?:section|sec\.?)\s+(\d{1,3}[A-Z]{0,4})\b", re.I)


def validate(answer: str, sources: list[dict]) -> dict:
    valid = {s["marker"] for s in sources}
    used = {f"S{m}" for m in MARK.findall(answer)}
    invalid = sorted(used - valid)
    known_secs = {s["section"].upper() for s in sources if s.get("section")} | \
                 {m.upper() for s in sources for m in SEC.findall(s["text"])}
    known_secs |= {m.upper() for s in sources for m in re.findall(r"\b(\d{1,3}[A-Z]{0,4})\b", s["label"])}
    unsupported = sorted({m.upper() for m in SEC.findall(answer)} - known_secs)
    return {"used": sorted(used & valid), "invalid_markers": invalid, "unsupported_sections": unsupported,
            "uncited": not used, "ok": not invalid and not unsupported and bool(used)}


def sanitize(answer: str, report: dict) -> str:
    """Strip fabricated markers; append a visible warning for unsupported section references."""
    for m in report["invalid_markers"]:
        answer = answer.replace(f"[{m}]", "")
    notes = []
    if report["unsupported_sections"]:
        notes.append("Section reference(s) " + ", ".join(report["unsupported_sections"]) +
                     " are not present in the retrieved sources and could not be verified.")
    if report["uncited"]:
        notes.append("This answer carries no source citations; treat it as unverified.")
    if notes:
        answer += "\n\n⚠️ **Verification notice:** " + " ".join(notes)
    return answer
