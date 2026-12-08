# Relevance cutoff from PDFs outside the benchmark: SafeDocs CC-MAIN-2021-31, zip 0000 (download it to safedocs/).
# 100 random English PDFs, one chat each, 40 off-topic questions each. Cutoff = p90 of the best cosine they reach,
# rounded down. Same rule for any embedding model, nothing taken from the benchmark.
#   cd backend && venv/bin/python -m calibration.calibrate_cutoff
import hashlib
import math
import random
import re
import uuid
import zipfile
from pathlib import Path

import fitz

from app.config import settings
from app.core import services
from app.modules.askai.services import retrieval

HERE = Path(__file__).resolve().parent
ZIP = HERE / "safedocs/0000.zip"
N_DOCS = 100
OFF = """What is the capital of Australia?|Who painted the Mona Lisa?|How many legs does a spider have?|What is the boiling point of water at sea level?|Who wrote Pride and Prejudice?|What is the tallest mountain in the world?|How do I bake sourdough bread?|What year did the first moon landing happen?|What is photosynthesis?|Who won the 2018 FIFA World Cup?|How far is Mars from the Sun?|What is the chemical symbol for gold?|How do vaccines work?|What language is spoken in Brazil?|Who invented the telephone?|What is the speed of light?|How many players are on a basketball team?|What causes earthquakes?|What is the largest ocean on Earth?|How do I change a car tyre?|What is the plot of Hamlet?|Which planet has the most moons?|What is a black hole?|How many bones are in the human body?|What is the recipe for guacamole?|Who is the author of the Harry Potter books?|What does DNA stand for?|How tall is the Eiffel Tower?|What is the population of Japan?|How do I learn to play the guitar?|What is the difference between a frog and a toad?|When did the Roman Empire fall?|What is the main ingredient in hummus?|How does a rainbow form?|What is the national animal of Scotland?|How long should I boil an egg?|Who discovered penicillin?|What is the currency of Switzerland?|How do bees make honey?|What is the longest river in Africa?""".split("|")
EN = {"the", "and", "of", "to", "in", "is", "for", "that", "with", "on"}


def benchmark_hashes() -> set:
    return {hashlib.sha256(p.read_bytes()).hexdigest() for p in (HERE.parent / "benchmark/data").rglob("*.pdf")}


def english_text_pdf(data: bytes) -> bool:
    try:
        with fitz.open(stream=data, filetype="pdf") as doc:
            if not 1 <= doc.page_count <= settings.MAX_PDF_PAGES:
                return False
            words = re.findall(r"[a-z]+", " ".join(p.get_text() for p in doc).lower())
    except Exception:
        return False
    return len(words) >= 200 and sum(w in EN for w in words) / len(words) > 0.08


def pct(xs, p):
    return sorted(xs)[min(len(xs) - 1, int(p * len(xs)))]


def main():
    skip = benchmark_hashes()
    with zipfile.ZipFile(ZIP) as z:
        names = sorted(n for n in z.namelist() if n.lower().endswith(".pdf"))
        random.seed(0)
        random.shuffle(names)
        picked = []
        for n in names:
            data = z.read(n)
            if hashlib.sha256(data).hexdigest() not in skip and english_text_pdf(data):
                picked.append((n, data))
            if len(picked) == N_DOCS:
                break
    print(f"{len(picked)} PDFs picked from {len(names)}")

    proc, vs = services.get_pdf_processor(), services.get_vector_store()
    off = []
    tmp = HERE / "_tmp.pdf"
    for n, data in picked:
        tmp.write_bytes(data)
        pages = proc.extract_with_pymupdf(str(tmp))  # text layer only, no LlamaParse credits
        chunks = proc.chunk_pages(pages, n, n)
        if not chunks:
            continue
        chat = str(uuid.uuid4())
        try:
            vs.add_chunks(vs.get_or_create_collection(chat), chunks)
            off += [max((x["similarity"] for x in retrieval.search(chat, q, 15)), default=0) for q in OFF]
        finally:
            vs.delete_collection(chat)
    tmp.unlink(missing_ok=True)

    print(f"model {settings.EMBEDDING_MODEL}, {len(off)} off-topic questions")
    print("off-topic best cosine p50 %.3f p90 %.3f p95 %.3f max %.3f" % (pct(off, .5), pct(off, .9), pct(off, .95), max(off)))
    print(f"CUTOFF {math.floor(pct(off, .9) * 100) / 100:.2f}  (current {settings.RELEVANCE_MIN_SIMILARITY})")


if __name__ == "__main__":
    main()
