# Frozen benchmark: OCR, retrieval and answering over real documents

Built once and frozen before any system work, so every later change is measured on the same, unchanged
test. It is deliberately hard: scores are expected to start low and leave room to improve.

## Rules

- `MANIFEST.json` holds the SHA-256 of every source document, derived file, task file and scoring file.
  `run.py` re-hashes all of them before every run and refuses to run on any mismatch.
- Nothing listed in the manifest is ever edited, and the benchmark is never re-frozen (`freeze.py` refuses
  if a manifest exists). If it ever needs to change, it becomes a new, separately named benchmark.
- `adapter.py` is the only file that changes with the system. It may only call the app's own pipeline code.
- Scorers are the official upstream code wherever one exists, copied verbatim at a pinned commit.

## Tracks

| Track | Data | Ground truth | Metric |
|---|---|---|---|
| `olmocr` | olmOCR-Bench: 33 typed/printed historical scans, 188 table pages, 231 multi-column pages, 62 dense small-print pages | Human-verified pass/fail checks (text present, reading order, table cell relations) | Official olmOCR-Bench checks; score = mean of per-split pass rates |
| `omnidoc` | OmniDocBench: 755 English page images (papers, books, slides, magazines, exam papers, newspapers, textbooks) | Expert-annotated text blocks, tables, reading order | Official OmniDocBench end-to-end scorer: text edit distance, table TEDS + edit distance, reading-order edit distance (lower edit distance is better) |
| `dude_ocr` | 47 DUDE documents with a real vector text layer, rasterised to images | Their original text layer = exact page text | Page normalised edit distance and word F1 |
| `dude_retrieval_pooled` | All 100 DUDE documents in one index | DUDE answers and answer pages | doc_hit@5, answer_in_context@5 (whole-word match), page_hit@5 |
| `dude_qa_original` | 100 DUDE documents as published (born-digital, scanned, scanned with an OCR layer, mixed) | 390 human-written questions/answers (official public release labels) | Official DUDE ANLS (threshold 0.5, list answers via Hungarian matching), plus abstention and retrieval diagnostics |
| `dude_qa_image_only` | The 47 vector-text documents, image-only | same questions | same |
| `dude_qa_true_text` | The 47 vector-text documents, given their exact text (perfect OCR) | same questions | same |

How to read the DUDE tracks together:
- `true_text` measures retrieval and answering alone, because OCR can't be the cause.
- `true_text` minus `image_only` is how much accuracy OCR costs.
- `original` is the real-world end-to-end number.

## Every exclusion, with its reason

- **olmOCR-Bench**
  - The 65 handwritten old-scan pages are excluded, because handwriting is out of scope for this product. All 98 pages were labelled by eye using a fixed rule: the dominant body text decides, and signatures and notes don't count. The labels are in `old_scans_labels.json`.
  - The 70 "absent" checks are excluded. They test output style (keeping page numbers or headers), which doesn't affect retrieval.
  - The math splits and the headers/footers split are not used.
  - One baseline check (not blank, not repeating) is added per PDF, exactly as the official scorer does.
- **OmniDocBench**
  - Only English pages are used.
  - The formula metric that needs TeX (CDM) is off; formulas are still scored by edit distance.
- **DUDE**
  - 21 sample questions that are absent from the official public release are excluded. They're listed in `frozen/build_info.json`.
  - The official release is used for answers and answer types. The sample file had dropped list labels and differs on 206 questions.
- **Every PDF with a text layer** gets an image-only copy, so no track can be passed by reading an embedded text layer instead of doing OCR.

## Known limits (stated, not fixed)

- DUDE documents are short (median 2 pages). Long-document retrieval is tested mainly by the pooled track.
- Some DUDE questions are about images or layout, so `true_text` can't reach 100%.
- There are only 14 unanswerable questions, so the abstention score is noisy (one question is about 7 points).
- OmniDocBench pages are mostly clean renders, not scans. Real-scan OCR is covered by olmOCR's typed old scans and DUDE's scanned documents.
- Our answer-in-context and page metrics are proxies. ANLS is the authoritative answer score.

## Running

```bash
python -m benchmark.fetch      # new machine only: pinned sources + OmniDocBench scorer env
python -m benchmark.build      # new machine only: rebuild derived files (verified by hash)
python -m benchmark.run        # all tracks; --tracks to choose; --resume results/<run> to continue
```

Parse results are cached per document hash and parser version in `data/cache/`. A change to retrieval or answering re-runs without re-parsing, so it uses no LlamaParse credits. A full uncached run parses about 1,800 pages and makes about 750 LLM calls (390 + 181 + 181).

## Sources (pinned)

| Source | Revision |
|---|---|
| DUDE sample (`jordyvl/DUDE_loader`) | `b3662175d3b2482d711f18559b7acc2a5bccc600` |
| DUDE official release labels (Zenodo record 7680617) | md5 `3a69c31c0d698b52a1ab43b30d91f8a4` |
| DUDE scorer (`Jordy-VL/DUDEeval`) | `8bd6deac0f9747e344338e3850f02bf76744d888` |
| olmOCR-Bench data (`allenai/olmOCR-bench`) | `54a96a6fb6a2bd3b297e59869491db4d3625b711` |
| olmOCR-Bench checks (`allenai/olmocr`) | `f7cfe4c22098b154c76b6ec950d1c0a464eecf8d` |
| OmniDocBench data (`opendatalab/OmniDocBench`, HF) | `aa1ee96d106dbe53d0ae59474d75c6e6d9b53fec` |
| OmniDocBench scorer (`opendatalab/OmniDocBench`, GitHub) | `0ff4f3cfbcd45636cc6d9933a551036893f0d83c` |
