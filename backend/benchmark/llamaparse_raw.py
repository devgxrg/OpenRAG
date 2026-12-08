"""Manual only: --fetch costs 3 credits a page, unless LlamaParse still has the same file and settings in
its own 48-hour cache, which is free.

    python -m benchmark.llamaparse_raw            # count what's missing
    python -m benchmark.llamaparse_raw --fetch    # fetch it
"""
import argparse
import asyncio
import json
import sys

from benchmark import run
from benchmark.adapter import RAW, raw_path
from app.core import services

INPUTS = [("olmocr_inputs.jsonl", "input"), ("omnidoc_pages.jsonl", "input"),
          ("dude_image_only.jsonl", "pdf"), ("dude_docs.jsonl", "pdf")]


def missing() -> list:
    paths = {run.ROOT / r[key] for name, key in INPUTS for r in run.load_jsonl(name)}
    return sorted(p for p in paths if not raw_path(p).exists())


async def fetch_all(paths: list, workers: int) -> None:
    live = services.get_pdf_processor().llama_parser
    sem, done = asyncio.Semaphore(workers), 0

    async def one(p):
        nonlocal done
        async with sem:
            try:
                (job_id, md), = await live._parse_one(str(p), None)
                js = await live._get_job_result(job_id, "json")
            except Exception as e:  # stays missing, the next run retries it
                print(f"FAILED {p.name}: {e!r}", flush=True)
                return
        meta = js.get("job_metadata") or {}
        f = raw_path(p)
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps({"job_id": job_id, "markdown": md["markdown"], "json": js}, ensure_ascii=False))
        tmp.rename(f)
        done += 1
        print(f"{done}/{len(paths)} credits={meta.get('credits_used')} cache_hit={meta.get('job_is_cache_hit')} {p.name}", flush=True)

    await asyncio.gather(*(one(p) for p in paths))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    todo = missing()
    print(f"{len(todo)} PDFs without a saved LlamaParse response in {RAW}")
    if not args.fetch or not todo:
        return
    if not services.get_pdf_processor().has_llamaparse:
        sys.exit("LLAMA_CLOUD_API_KEY missing")
    RAW.mkdir(parents=True, exist_ok=True)
    asyncio.run(fetch_all(todo, args.workers))


if __name__ == "__main__":
    main()
