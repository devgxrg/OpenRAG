"""Download every benchmark source at its pinned revision into benchmark/data/ and set up the
OmniDocBench scorer environment. Safe to re-run (skips what is present). After fetching on a new
machine: `python -m benchmark.build`, then `python -m benchmark.run` verifies all hashes.

    python -m benchmark.fetch
"""
import json
import subprocess
import tarfile
import urllib.request
from pathlib import Path

from huggingface_hub import hf_hub_download, snapshot_download

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"

HF = [
    ("jordyvl/DUDE_loader", "b3662175d3b2482d711f18559b7acc2a5bccc600", "dude",
     ["data/DUDE_sample_pdfs.tar.gz", "data/DUDE_sample_dataset.json"]),
    ("allenai/olmOCR-bench", "54a96a6fb6a2bd3b297e59869491db4d3625b711", "olmocr",
     [f"bench_data/{s}.jsonl" for s in ("old_scans", "table_tests", "multi_column", "long_tiny_text")]
     + [f"bench_data/pdfs/{s}/*" for s in ("old_scans", "tables", "multi_column", "long_tiny_text")]),
    ("opendatalab/OmniDocBench", "aa1ee96d106dbe53d0ae59474d75c6e6d9b53fec", "omnidocbench", ["OmniDocBench.json"]),
]
ZENODO = ("https://zenodo.org/records/7680617/files/2023-03-09_DUDE_gt_release-candidate_PUBLIC.json?download=1",
          DATA / "dude/zenodo/DUDE_gt_release-candidate_PUBLIC.json")
OMNI_REPO, OMNI_COMMIT = "https://github.com/opendatalab/OmniDocBench.git", "0ff4f3cfbcd45636cc6d9933a551036893f0d83c"


def main() -> None:
    for repo, rev, name, patterns in HF:
        snapshot_download(repo_id=repo, repo_type="dataset", revision=rev, allow_patterns=patterns,
                          local_dir=DATA / name, max_workers=2)

    pdfs = DATA / "dude/pdfs"
    if not pdfs.exists():
        with tarfile.open(DATA / "dude/data/DUDE_sample_pdfs.tar.gz") as t:
            t.extractall(pdfs, filter="data")

    url, dst = ZENODO
    if not dst.exists():
        dst.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(url, dst)

    # OmniDocBench: only the English page images are used.
    pages = json.loads((DATA / "omnidocbench/OmniDocBench.json").read_text())
    names = sorted({"images/" + Path(p["page_info"]["image_path"]).name for p in pages
                    if p["page_info"]["page_attribute"].get("language") == "english"})
    # By exact name: some filenames contain [ ] which allow_patterns would treat as a glob class.
    for n in names:
        if not (DATA / "omnidocbench" / n).exists():
            hf_hub_download("opendatalab/OmniDocBench", n, repo_type="dataset", revision=HF[2][1], local_dir=DATA / "omnidocbench")

    tools = DATA / "tools"
    tools.mkdir(exist_ok=True)
    if not (tools / "OmniDocBench").exists():
        subprocess.run(["git", "clone", "-q", OMNI_REPO], cwd=tools, check=True)
    subprocess.run(["git", "-C", str(tools / "OmniDocBench"), "checkout", "-q", OMNI_COMMIT], check=True)
    if not (tools / "omnidoc-venv").exists():
        subprocess.run(["python3.10", "-m", "venv", str(tools / "omnidoc-venv")], check=True)
        subprocess.run([str(tools / "omnidoc-venv/bin/pip"), "install", "-q", "-e", str(tools / "OmniDocBench")], check=True)
    print("sources ready")


if __name__ == "__main__":
    main()
