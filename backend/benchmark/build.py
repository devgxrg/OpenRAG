"""Build the frozen benchmark from the pinned sources in benchmark/data/.

    python -m benchmark.build

Deterministic: the same sources and the same PyMuPDF version give byte-identical outputs
(freeze.py checks this by building twice). Writes:
  frozen/*.jsonl, frozen/build_info.json      small task files, committed
  data/derived/...                            image-only PDFs, hashed in MANIFEST.json, not committed
"""
import hashlib
import json
from collections import Counter
from pathlib import Path

import fitz

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
FROZEN = ROOT / "frozen"
DERIVED = DATA / "derived"
DPI = 200  # rasterisation resolution for every image-only copy

DUDE_SAMPLE = DATA / "dude/data/DUDE_sample_dataset.json"
DUDE_RELEASE = DATA / "dude/zenodo/DUDE_gt_release-candidate_PUBLIC.json"
DUDE_PDFS = DATA / "dude/pdfs/sample"
OLMOCR = DATA / "olmocr/bench_data"
OLMOCR_SPLITS = {"old_scans": "old_scans", "table_tests": "tables", "multi_column": "multi_column", "long_tiny_text": "long_tiny_text"}
OMNI_JSON = DATA / "omnidocbench/OmniDocBench.json"
OMNI_IMAGES = DATA / "omnidocbench/images"
OLD_SCAN_LABELS = ROOT / "old_scans_labels.json"  # {pdf: "typed" | "handwritten"}; handwritten pages are excluded


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def rel(path: Path) -> str:
    return str(path.relative_to(ROOT))


def write_jsonl(path: Path, rows) -> None:
    path.write_text("".join(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n" for r in rows))


def save_pdf(doc: fitz.Document, dst: Path) -> None:
    doc.set_metadata({})
    dst.parent.mkdir(parents=True, exist_ok=True)
    doc.save(dst, garbage=4, deflate=True, no_new_id=True)


def rasterize(src: Path, dst: Path) -> None:
    """Every page becomes a single image, so nothing can be read without OCR."""
    s, out = fitz.open(src), fitz.open()
    for pg in s:
        pix = pg.get_pixmap(dpi=DPI, alpha=False)
        page = out.new_page(width=pg.rect.width, height=pg.rect.height)
        page.insert_image(page.rect, pixmap=pix)
    save_pdf(out, dst)


def image_to_pdf(img: Path, dst: Path) -> None:
    pix = fitz.Pixmap(str(img))
    out = fitz.open()
    page = out.new_page(width=pix.width * 72 / DPI, height=pix.height * 72 / DPI)
    page.insert_image(page.rect, filename=str(img))
    save_pdf(out, dst)


def has_text_layer(doc: fitz.Document) -> bool:
    return any(len(pg.get_text().strip()) >= 20 for pg in doc)


def page_kind(pg: fitz.Page) -> str:
    """'scan' if one image covers >= 80% of the page (with or without a hidden OCR layer)."""
    area = abs(pg.rect)
    cover = 0.0
    for img in pg.get_images(full=True):
        for r in pg.get_image_rects(img[0]):
            cover = max(cover, abs(r & pg.rect) / area)
    text = len(pg.get_text().strip()) >= 100
    if cover >= 0.8:
        return "scan+ocr-layer" if text else "scan-image-only"
    return "vector-text" if text else "other"


def doc_kind(doc: fitz.Document) -> str:
    kinds = Counter(page_kind(pg) for pg in doc)
    top, n = kinds.most_common(1)[0]
    return top if n >= 0.8 * doc.page_count else "mixed"


def build_dude() -> dict:
    release = {r["questionId"]: r for r in json.loads(DUDE_RELEASE.read_text())}
    sample = json.loads(DUDE_SAMPLE.read_text())

    docs = {}
    for pdf in sorted(DUDE_PDFS.glob("*.pdf")):
        d = fitz.open(pdf)
        docs[pdf.stem] = {"doc_id": pdf.stem, "pdf": rel(pdf), "sha256": sha256(pdf), "pages": d.page_count, "kind": doc_kind(d)}

    questions, dropped = [], []
    for q in sample:
        r = release.get(q["questionId"])
        if r is None:  # not in the official public release: excluded rather than scored on stale labels
            dropped.append(q["questionId"])
            continue
        pages = sorted({bb["page"] for grp in (r.get("answers_page_bounding_boxes") or []) for bb in grp})
        questions.append({
            "qid": r["questionId"], "doc_id": r["docId"], "question": r["question"],
            "answer_type": r["answer_type"], "answers": r["answers"], "answers_variants": r.get("answers_variants") or [],
            "evidence_pages": pages, "doc_kind": docs[r["docId"]]["kind"],
        })

    truetext, image_only = [], []
    for doc_id, meta in docs.items():
        if meta["kind"] != "vector-text":
            continue
        d = fitz.open(ROOT / meta["pdf"])
        truetext.append({"doc_id": doc_id, "pages": [pg.get_text() for pg in d]})
        dst = DERIVED / "dude_image_only" / f"{doc_id}.pdf"
        rasterize(ROOT / meta["pdf"], dst)
        image_only.append({"doc_id": doc_id, "pdf": rel(dst)})

    write_jsonl(FROZEN / "dude_docs.jsonl", docs.values())
    write_jsonl(FROZEN / "dude_questions.jsonl", questions)
    write_jsonl(FROZEN / "dude_truetext.jsonl", truetext)
    write_jsonl(FROZEN / "dude_image_only.jsonl", image_only)
    return {
        "questions": len(questions), "dropped_not_in_release": sorted(dropped),
        "docs_by_kind": dict(Counter(m["kind"] for m in docs.values())),
        "questions_by_type": dict(Counter(q["answer_type"] for q in questions)),
        "questions_by_doc_kind": dict(Counter(q["doc_kind"] for q in questions)),
        "truetext_docs": len(truetext),
    }


def build_olmocr() -> dict:
    labels = json.loads(OLD_SCAN_LABELS.read_text())
    tests, inputs = [], {}
    for src, split in OLMOCR_SPLITS.items():
        for line in (OLMOCR / f"{src}.jsonl").read_text().splitlines():
            if not line.strip():
                continue
            t = json.loads(line)
            if t["type"] == "absent":  # output-style check (page numbers/headers kept), not relevant to RAG
                continue
            if split == "old_scans" and labels[t["pdf"]] == "handwritten":  # handwriting is out of scope
                continue
            t["split"] = "old_scans_typed" if split == "old_scans" else split
            tests.append(t)
            inputs.setdefault(t["pdf"], t["split"])

    # Official scorer adds one baseline check per PDF that has none (benchmark.py main()).
    have_baseline = {t["pdf"] for t in tests if t["type"] == "baseline"}
    for pdf, split in inputs.items():
        if pdf not in have_baseline:
            tests.append({"pdf": pdf, "page": 1, "id": f"{pdf}_baseline", "type": "baseline", "split": split})

    rows = []
    for pdf, split in sorted(inputs.items()):
        src = OLMOCR / "pdfs" / pdf
        if has_text_layer(fitz.open(src)):
            dst = DERIVED / "olmocr_image_only" / pdf
            rasterize(src, dst)
            rows.append({"pdf": pdf, "split": split, "input": rel(dst), "rasterized": True})
        else:
            rows.append({"pdf": pdf, "split": split, "input": rel(src), "rasterized": False})

    write_jsonl(FROZEN / "olmocr_tests.jsonl", sorted(tests, key=lambda t: t["id"]))
    write_jsonl(FROZEN / "olmocr_inputs.jsonl", rows)
    return {
        "tests_by_split": dict(Counter(t["split"] for t in tests)),
        "tests_by_type": dict(Counter(t["type"] for t in tests)),
        "pdfs_by_split": dict(Counter(r["split"] for r in rows)),
        "pdfs_rasterized": sum(r["rasterized"] for r in rows),
    }


def build_omnidoc() -> dict:
    pages = json.loads(OMNI_JSON.read_text())
    rows = []
    for p in pages:
        attr = p["page_info"]["page_attribute"]
        if attr.get("language") != "english":
            continue
        name = Path(p["page_info"]["image_path"]).name
        dst = DERIVED / "omnidoc_pdf" / f"{name[:-4]}.pdf"
        image_to_pdf(OMNI_IMAGES / name, dst)
        rows.append({"image": name, "pred_md": f"{name[:-4]}.md", "input": rel(dst), "data_source": attr.get("data_source")})
    rows.sort(key=lambda r: r["image"])
    write_jsonl(FROZEN / "omnidoc_pages.jsonl", rows)
    return {"pages": len(rows), "pages_by_source": dict(Counter(r["data_source"] for r in rows))}


def main() -> None:
    FROZEN.mkdir(exist_ok=True)
    info = {
        "pymupdf": fitz.VersionBind, "dpi": DPI,
        "dude": build_dude(), "olmocr": build_olmocr(), "omnidoc": build_omnidoc(),
    }
    (FROZEN / "build_info.json").write_text(json.dumps(info, indent=1, sort_keys=True) + "\n")
    print(json.dumps(info, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
