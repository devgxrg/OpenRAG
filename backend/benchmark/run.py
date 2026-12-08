"""Run the frozen benchmark against the system described by adapter.py.

    python -m benchmark.run                      # all tracks
    python -m benchmark.run --tracks olmocr dude_ocr
    python -m benchmark.run --resume results/<run_dir>

Refuses to run unless every file listed in MANIFEST.json still has its frozen hash.
Results go to results/<utc-time>_<git-sha>/ (one JSON per track, plus summary.json/summary.md).
"""
import argparse
import dataclasses
import hashlib
import json
import shutil
import statistics
import subprocess
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FROZEN = ROOT / "frozen"
MANIFEST = ROOT / "MANIFEST.json"
CACHE = ROOT / "data/cache/parse"
TOOL = ROOT / "data/tools/OmniDocBench"
TOOL_PY = ROOT / "data/tools/omnidoc-venv/bin/python"
K = 5  # retrieval depth for every retrieval metric
ANLS_THRESHOLD = 0.5
TRACKS = ["olmocr", "omnidoc", "dude_ocr", "dude_retrieval_pooled", "dude_qa_original", "dude_qa_image_only", "dude_qa_true_text"]


# ---------------------------------------------------------------- integrity
def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def verify_manifest() -> str:
    if not MANIFEST.exists():
        sys.exit("MANIFEST.json missing: the benchmark is not frozen yet (python -m benchmark.freeze).")
    m = json.loads(MANIFEST.read_text())
    bad = [p for p, h in m["files"].items() if not (ROOT / p).exists() or sha256(ROOT / p) != h]
    head = subprocess.run(["git", "-C", str(TOOL), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    code_changed = subprocess.run(["git", "-C", str(TOOL), "diff", "--quiet", "HEAD", "--", "src", "pdf_validation.py"]).returncode != 0
    if head != m["omnidoc_tool"]["commit"] or code_changed:
        bad.append(f"OmniDocBench scorer (expected {m['omnidoc_tool']['commit']}, got {head}, code changed={code_changed})")
    if bad:
        sys.exit("Benchmark integrity check FAILED, refusing to run:\n  " + "\n  ".join(bad[:20]) + (f"\n  ... {len(bad)-20} more" if len(bad) > 20 else ""))
    return sha256(MANIFEST)


def load_jsonl(name: str) -> list:
    return [json.loads(line) for line in (FROZEN / name).read_text().splitlines() if line.strip()]


# ---------------------------------------------------------------- parsing (cached)
def parse(system, pdf: Path) -> dict:
    d = CACHE / system.parser_id()
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"{sha256(pdf)}.json"
    if f.exists():
        return json.loads(f.read_text())
    t = time.time()
    try:
        out = system.parse_pdf(pdf)
    except Exception as e:  # a parse failure is a result, not a crash
        out = {"engine": "error", "error": repr(e), "pages": []}
    out["parse_seconds"] = round(time.time() - t, 2)
    f.write_text(json.dumps(out, ensure_ascii=False))
    return out


def page(parsed: dict, i: int) -> str:
    return parsed["pages"][i] if 0 <= i < len(parsed["pages"]) else ""


# ---------------------------------------------------------------- tracks
def track_olmocr(system, out: Path) -> dict:
    from benchmark.scoring import olmocr_checks as oc
    classes = {"present": oc.TextPresenceTest, "order": oc.TextOrderTest, "table": oc.TableTest, "baseline": oc.BaselineTest}
    inputs = {r["pdf"]: r for r in load_jsonl("olmocr_inputs.jsonl")}
    parsed = {pdf: parse(system, ROOT / r["input"]) for pdf, r in inputs.items()}
    rows, by_split = [], defaultdict(list)
    for t in load_jsonl("olmocr_tests.jsonl"):
        cls = classes[t["type"]]
        kwargs = {f.name: t[f.name] for f in dataclasses.fields(cls) if f.name in t}
        passed, why = cls(**kwargs).run(page(parsed[t["pdf"]], t["page"] - 1))
        by_split[t["split"]].append(passed)
        rows.append({"id": t["id"], "split": t["split"], "type": t["type"], "passed": passed, "why": why})
    splits = {s: round(sum(v) / len(v), 4) for s, v in sorted(by_split.items())}
    engines = defaultdict(int)
    for p in parsed.values():
        engines[p.get("engine")] += 1
    (out / "olmocr_items.json").write_text(json.dumps(rows, indent=0))
    # Same aggregation as olmOCR-Bench: mean of per-split pass rates.
    return {"pass_rate_by_split": splits, "score": round(statistics.mean(splits.values()), 4),
            "tests": len(rows), "parse_engines": dict(engines)}


def track_omnidoc(system, out: Path) -> dict:
    pred = out / "omnidoc_pred"
    pred.mkdir(exist_ok=True)
    engines = defaultdict(int)
    for r in load_jsonl("omnidoc_pages.jsonl"):
        p = parse(system, ROOT / r["input"])
        engines[p.get("engine")] += 1
        (pred / r["pred_md"]).write_text("\n\n".join(p["pages"]))
    cfg = (ROOT / "scoring/omnidoc_end2end.yaml").read_text()
    cfg = cfg.replace("__GT__", str(ROOT / "data/omnidocbench/OmniDocBench.json")).replace("__PRED__", str(pred))
    (out / "omnidoc_config.yaml").write_text(cfg)
    shutil.rmtree(TOOL / "result", ignore_errors=True)
    (TOOL / "result").mkdir()
    proc = subprocess.run([str(TOOL_PY), "pdf_validation.py", "--config", str(out / "omnidoc_config.yaml")], cwd=TOOL, capture_output=True, text=True)
    (out / "omnidoc_scorer.log").write_text(proc.stdout[-20000:] + "\n" + proc.stderr[-20000:])
    res = TOOL / "result" / f"{pred.name}_quick_match_metric_result.json"  # scorer names results after the prediction folder
    if proc.returncode != 0 or not res.exists():
        return {"error": f"official scorer failed (exit {proc.returncode}), see omnidoc_scorer.log"}
    shutil.copytree(TOOL / "result", out / "omnidoc_result")
    m = json.loads(res.read_text())

    def pick(cat, metric):
        return m.get(cat, {}).get("all", {}).get(metric)
    return {"text_edit_dist": pick("text_block", "Edit_dist"), "table_TEDS": pick("table", "TEDS"),
            "table_edit_dist": pick("table", "Edit_dist"), "reading_order_edit_dist": pick("reading_order", "Edit_dist"),
            "formula_edit_dist": pick("display_formula", "Edit_dist"), "pages": sum(engines.values()), "parse_engines": dict(engines)}


def track_dude_ocr(system, out: Path) -> dict:
    from benchmark.scoring.text_metrics import page_ned, word_f1
    gold = {r["doc_id"]: r["pages"] for r in load_jsonl("dude_truetext.jsonl")}
    rows = []
    for r in load_jsonl("dude_image_only.jsonl"):
        p = parse(system, ROOT / r["pdf"])
        for i, g in enumerate(gold[r["doc_id"]]):
            rows.append({"doc_id": r["doc_id"], "page": i, "ned": page_ned(g, page(p, i)), "word_f1": word_f1(g, page(p, i)), "engine": p.get("engine")})
    (out / "dude_ocr_items.json").write_text(json.dumps(rows, indent=0))
    return {"pages": len(rows), "mean_page_ned": round(statistics.mean(r["ned"] for r in rows), 4),
            "mean_page_word_f1": round(statistics.mean(r["word_f1"] for r in rows), 4)}


def track_dude_retrieval_pooled(system, out: Path) -> dict:
    """All 100 documents in one index; each question must find its own document."""
    from benchmark.scoring.text_metrics import contains_answer
    docs = load_jsonl("dude_docs.jsonl")
    h = system.new_index()
    try:
        for d in docs:
            system.add_document(h, d["doc_id"], parse(system, ROOT / d["pdf"]))
        rows = []
        for q in load_jsonl("dude_questions.jsonl"):
            if q["answer_type"] not in ("extractive", "list/extractive"):
                continue
            hits = [x for x in system.retrieve(h, q["question"], K) if (x.get("text") or "").strip()]  # empty chunks carry no evidence
            own = [x for x in hits if x["doc_id"] == q["doc_id"]]
            rows.append({"qid": q["qid"], "doc_hit": bool(own),
                         "answer_in_context": contains_answer(q["answer_type"], q["answers"], " ".join(x["text"] for x in own)),
                         "page_hit": (any(x["page"] in q["evidence_pages"] for x in own) if q["evidence_pages"] else None)})
    finally:
        system.drop_index(h)
    (out / "dude_retrieval_pooled_items.json").write_text(json.dumps(rows, indent=0))
    ph = [r["page_hit"] for r in rows if r["page_hit"] is not None]
    return {"questions": len(rows), f"doc_hit@{K}": round(sum(r["doc_hit"] for r in rows) / len(rows), 4),
            f"answer_in_context@{K}": round(sum(r["answer_in_context"] for r in rows) / len(rows), 4),
            f"page_hit@{K}": round(sum(ph) / len(ph), 4) if ph else None, "page_labelled_questions": len(ph)}


def _dude_qa(system, out: Path, name: str, docs: dict, add) -> dict:
    """docs: doc_id -> source for add(h, doc_id, source). One index per document, as in DUDE."""
    from benchmark.scoring.dude_anls import score_question
    from benchmark.scoring.text_metrics import contains_answer
    qs = [q for q in load_jsonl("dude_questions.jsonl") if q["doc_id"] in docs]
    items_f = out / f"{name}_items.jsonl"
    done = {json.loads(line)["qid"] for line in items_f.read_text().splitlines()} if items_f.exists() else set()
    by_doc = defaultdict(list)
    for q in qs:
        if q["qid"] not in done:
            by_doc[q["doc_id"]].append(q)
    for n, (doc_id, doc_qs) in enumerate(sorted(by_doc.items()), 1):
        h = system.new_index()
        try:
            add(h, doc_id, docs[doc_id])
            for q in doc_qs:
                rec = {"qid": q["qid"], "answer_type": q["answer_type"], "doc_kind": q["doc_kind"]}
                try:
                    r = system.answer(h, q["question"])
                    ctx = [c for c in r["contexts"] if (c.get("text") or "").strip()][:K]  # empty chunks carry no evidence
                    own = " ".join(c["text"] for c in ctx if c.get("doc_id") == doc_id)
                    answerable = q["answer_type"] != "not-answerable"
                    rec.update({
                        "error": None, "pred": r["answers"], "reply": r["reply"][:2000],
                        "anls": score_question(q["answer_type"], q["answers"], r["answers"], ANLS_THRESHOLD),
                        "abstained": r["answers"] == [],
                        "answer_in_reply": contains_answer(q["answer_type"], q["answers"], r["reply"]) if answerable else None,
                        "answer_in_context": contains_answer(q["answer_type"], q["answers"], own) if q["answer_type"] in ("extractive", "list/extractive") else None,
                        "page_hit": any(c.get("page") in q["evidence_pages"] for c in ctx if c.get("doc_id") == doc_id) if q["evidence_pages"] else None,
                    })
                except Exception as e:  # infrastructure failure: scored 0, counted separately, never as abstention
                    rec.update({"error": repr(e)[:500], "anls": 0.0, "abstained": False})
                with open(items_f, "a") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        finally:
            system.drop_index(h)
        print(f"  {name}: {n}/{len(by_doc)} documents", flush=True)

    rows = [json.loads(line) for line in items_f.read_text().splitlines()]

    def mean(vals):
        vals = [v for v in vals if v is not None]
        return round(sum(vals) / len(vals), 4) if vals else None

    groups = defaultdict(list)
    for r in rows:
        groups[("answer_type", r["answer_type"])].append(r["anls"])
        groups[("doc_kind", r["doc_kind"])].append(r["anls"])
    na = [r for r in rows if r["answer_type"] == "not-answerable"]
    ans = [r for r in rows if r["answer_type"] != "not-answerable" and not r.get("error")]
    return {
        "questions": len(rows), "errors": sum(bool(r.get("error")) for r in rows),
        "anls": mean(r["anls"] for r in rows),
        "anls_by_answer_type": {k[1]: mean(v) for k, v in sorted(groups.items()) if k[0] == "answer_type"},
        "anls_by_doc_kind": {k[1]: mean(v) for k, v in sorted(groups.items()) if k[0] == "doc_kind"},
        "not_answerable_correct": mean(r["anls"] for r in na), "not_answerable_n": len(na),
        "false_abstain_rate": mean(float(r["abstained"]) for r in ans),
        "answer_in_reply": mean(r.get("answer_in_reply") for r in ans),
        f"answer_in_context@{K}": mean(r.get("answer_in_context") for r in ans),
        f"page_hit@{K}": mean(r.get("page_hit") for r in ans),
    }


def track_dude_qa_original(system, out):
    docs = {d["doc_id"]: ROOT / d["pdf"] for d in load_jsonl("dude_docs.jsonl")}
    return _dude_qa(system, out, "dude_qa_original", docs, lambda h, i, p: system.add_document(h, i, parse(system, p)))


def track_dude_qa_image_only(system, out):
    docs = {r["doc_id"]: ROOT / r["pdf"] for r in load_jsonl("dude_image_only.jsonl")}
    return _dude_qa(system, out, "dude_qa_image_only", docs, lambda h, i, p: system.add_document(h, i, parse(system, p)))


def track_dude_qa_true_text(system, out):
    docs = {r["doc_id"]: r["pages"] for r in load_jsonl("dude_truetext.jsonl")}
    return _dude_qa(system, out, "dude_qa_true_text", docs, lambda h, i, pages: system.add_pages(h, i, pages))


# ---------------------------------------------------------------- main
def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tracks", nargs="+", choices=TRACKS, default=TRACKS)
    ap.add_argument("--resume", help="existing results/<run> folder to continue")
    args = ap.parse_args()

    manifest_hash = verify_manifest()
    sys.path.insert(0, str(ROOT.parent))
    from benchmark.adapter import System
    system = System()
    info = system.info()

    if args.resume:
        out = Path(args.resume).resolve()
        prev = json.loads((out / "run.json").read_text())
        if prev["manifest_sha256"] != manifest_hash or prev["system"] != info:
            sys.exit("Cannot resume: benchmark or system configuration differs from the original run.")
    else:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        out = ROOT / "results" / f"{stamp}_{(info.get('git_commit') or 'nogit')[:7]}"
        out.mkdir(parents=True)
        (out / "run.json").write_text(json.dumps({"manifest_sha256": manifest_hash, "system": info, "tracks": args.tracks}, indent=1))

    summary_f = out / "summary.json"
    summary = json.loads(summary_f.read_text()) if summary_f.exists() else {}
    for name in args.tracks:
        print(f"== {name}", flush=True)
        t = time.time()
        summary[name] = globals()[f"track_{name}"](system, out)
        summary[name]["seconds"] = round(time.time() - t)
        summary_f.write_text(json.dumps(summary, indent=1))
        print(json.dumps(summary[name], indent=1), flush=True)

    lines = [f"# Benchmark run {out.name}", "", f"manifest `{manifest_hash[:16]}`", "", "```json", json.dumps(info, indent=1), "```", ""]
    for name, res in summary.items():
        lines += [f"## {name}", "", "```json", json.dumps(res, indent=1), "```", ""]
    (out / "summary.md").write_text("\n".join(lines))
    print(f"\nresults: {out}")


if __name__ == "__main__":
    main()
