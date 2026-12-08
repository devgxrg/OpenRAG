"""Freeze the benchmark: build twice (must be byte-identical), self-check the scorers, then write
MANIFEST.json with the SHA-256 of every source, derived, task and scoring file. Run once.

    python -m benchmark.freeze

Refuses to run if MANIFEST.json already exists. After this, run.py verifies every hash on every run,
so the benchmark cannot be changed (made easier or harder) without that being detected.
"""
import json
import os
import stat
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from benchmark import build, selfcheck
from benchmark.run import MANIFEST, ROOT, TOOL, sha256

CODE = ["build.py", "run.py", "freeze.py", "selfcheck.py", "fetch.py", "README.md", "old_scans_labels.json",
        "scoring/__init__.py", "scoring/dude_anls.py", "scoring/olmocr_checks.py", "scoring/olmocr_table_parsing.py",
        "scoring/olmocr_repeatdetect.py", "scoring/text_metrics.py", "scoring/omnidoc_end2end.yaml"]


def tracked_files() -> list:
    data = ROOT / "data"
    files = [data / "dude/data/DUDE_sample_dataset.json", data / "dude/zenodo/DUDE_gt_release-candidate_PUBLIC.json",
             data / "omnidocbench/OmniDocBench.json"]
    files += sorted((data / "dude/pdfs/sample").glob("*.pdf"))
    files += sorted((data / "olmocr/bench_data").glob("*.jsonl"))
    for r in build_jsonl("olmocr_inputs.jsonl"):
        files.append(data / "olmocr/bench_data/pdfs" / r["pdf"])
    for r in build_jsonl("omnidoc_pages.jsonl"):
        files.append(data / "omnidocbench/images" / r["image"])
    files += sorted(p for p in (data / "derived").rglob("*") if p.is_file())
    files += sorted(p for p in (ROOT / "frozen").iterdir() if p.is_file())
    files += [ROOT / c for c in CODE]
    return files


def build_jsonl(name):
    return [json.loads(line) for line in (ROOT / "frozen" / name).read_text().splitlines() if line.strip()]


def main() -> None:
    if MANIFEST.exists():
        sys.exit("MANIFEST.json already exists: the benchmark is frozen. It is never re-frozen.")
    build.main()
    first = {str(p.relative_to(ROOT)): sha256(p) for p in tracked_files()}
    build.main()
    second = {str(p.relative_to(ROOT)): sha256(p) for p in tracked_files()}
    diff = [p for p in first if first[p] != second.get(p)]
    if diff or first.keys() != second.keys():
        sys.exit(f"Build is not deterministic, refusing to freeze: {diff[:10]}")
    selfcheck.main()

    commit = subprocess.run(["git", "-C", str(TOOL), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    manifest = {
        "frozen_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "note": "Any change to a listed file makes run.py refuse to run. Do not edit; do not re-freeze.",
        "omnidoc_tool": {"repo": "https://github.com/opendatalab/OmniDocBench", "commit": commit},
        "files": second,
    }
    MANIFEST.write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n")
    for p in [MANIFEST] + [ROOT / f for f in second]:
        os.chmod(p, os.stat(p).st_mode & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))
    print(f"frozen: {len(second)} files, manifest sha256 {sha256(MANIFEST)}")


if __name__ == "__main__":
    main()
