"""Evaluation harness.  python -m eval.run_eval eval/dataset.jsonl [--llm]

Dataset line (JSONL):
 {"id":"q1","question":"...","tax_year":"2026-27","expected":[{"act":"Income-tax Act, 2025","section":"2"}],
  "must_contain":["..."], "unanswerable": false}
Only add items you have verified against the official text. `unanswerable:true` items must produce no_evidence.

Metrics: retrieval precision@k / recall@k / MRR against expected provisions; with --llm also citation correctness,
unsupported-claim rate and keyword faithfulness (answer contains the must_contain strings)."""
import argparse
import json
import sys
from pathlib import Path


def key(act, section):
    return (act, str(section).upper())


def retrieval_metrics(expected, retrieved_keys):
    exp = {key(e["act"], e["section"]) for e in expected}
    got = list(dict.fromkeys(retrieved_keys))
    hit = [k for k in got if k in exp]
    precision = len(hit) / len(got) if got else 0.0
    recall = len(hit) / len(exp) if exp else 1.0
    rr = next((1 / (i + 1) for i, k in enumerate(got) if k in exp), 0.0)
    return precision, recall, rr


def run(rows, engine, db, use_llm=False):
    from app.rag.query import analyze
    agg = {"n": 0, "precision": 0.0, "recall": 0.0, "mrr": 0.0, "answerable": 0, "cite_ok": 0,
           "unsupported": 0, "faithful": 0, "refusal_ok": 0, "unanswerable": 0}
    details = []
    for r in rows:
        agg["n"] += 1
        if r.get("unanswerable"):
            agg["unanswerable"] += 1
            res = engine.answer(db, r["question"], tax_year=r.get("tax_year"))
            ok = res.status in ("no_evidence", "clarification")
            agg["refusal_ok"] += ok
            details.append({"id": r["id"], "refused_correctly": ok}); continue
        agg["answerable"] += 1
        qa = analyze(r["question"], selected_tax_year=r.get("tax_year"))
        hits = engine.retriever.retrieve(db, qa, r["question"])
        hits = engine.retriever.expand_parents(db, hits, engine.s.context_top_n)
        p, rc, rr = retrieval_metrics(r["expected"], [key(h.chunk.act_name, h.chunk.section_number or h.chunk.rule_number) for h in hits])
        agg["precision"] += p; agg["recall"] += rc; agg["mrr"] += rr
        d = {"id": r["id"], "precision": p, "recall": rc}
        if use_llm:
            res = engine.answer(db, r["question"], tax_year=r.get("tax_year"))
            rep = res.citation_report or {}
            cited = {s["marker"]: key(s["act_name"], s["section"]) for s in res.sources}
            exp = {key(e["act"], e["section"]) for e in r["expected"]}
            agg["cite_ok"] += bool(rep.get("used")) and any(cited.get(m) in exp for m in rep.get("used", []))
            agg["unsupported"] += bool(rep.get("unsupported_sections") or rep.get("invalid_markers"))
            agg["faithful"] += all(s.lower() in res.answer.lower() for s in r.get("must_contain", []))
            d["answer"] = res.answer[:300]
        details.append(d)
    a = max(agg["answerable"], 1)
    summary = {"questions": agg["n"], "retrieval_precision": agg["precision"] / a, "retrieval_recall": agg["recall"] / a,
               "mrr": agg["mrr"] / a, "refusal_accuracy": agg["refusal_ok"] / max(agg["unanswerable"], 1)}
    if use_llm:
        summary |= {"citation_correctness": agg["cite_ok"] / a, "unsupported_claim_rate": agg["unsupported"] / a,
                    "keyword_faithfulness": agg["faithful"] / a}
    return summary, details


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("dataset", type=Path); ap.add_argument("--llm", action="store_true")
    a = ap.parse_args()
    from app.db import SessionLocal
    from app.deps import get_engine
    rows = [json.loads(l) for l in a.dataset.read_text(encoding="utf-8").splitlines() if l.strip()]
    if not rows:
        print("Dataset is empty. Add verified questions first (see docstring)."); return 1
    summary, details = run(rows, get_engine(), SessionLocal(), a.llm)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
