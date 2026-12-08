# Could a cross-encoder beat cosine as the relevance gate? Cutoff picked the same way as calibrate_cutoff.py
# (outside PDFs, off-topic questions plus fragments like "and that?"), then checked once on the benchmark's real
# questions: how many would it wrongly refuse. Result in reranker.txt: cosine won, so no reranker.
#   cd backend && venv/bin/python -m calibration.calibrate_reranker
import json
import math
import uuid
import zipfile

from sentence_transformers import CrossEncoder

from app.config import settings
from app.core import services
from app.modules.askai.services import retrieval
from benchmark import run
from benchmark.adapter import System
from calibration import calibrate_cutoff as cc

MODELS = ["cross-encoder/ms-marco-MiniLM-L6-v2", "mixedbread-ai/mxbai-rerank-xsmall-v1"]
FRAGMENTS = "hi|hello|thanks|ok|and that?|why?|how many?|and when?|what about it?|tell me more|noice|cool|yes|no|what?|explain|really?|and the other one?|go on|more".split("|")


def best(models, chat, q):
    hits = retrieval.search(chat, q, settings.RAG_TOP_K)
    if not hits:
        return {n: -math.inf for n in models} | {"cosine": 0.0}
    out = {n: float(max(m.predict([(q, h["content"]) for h in hits]))) for n, m in models.items()}
    return out | {"cosine": max(h["similarity"] for h in hits)}


def main():
    models = {n: CrossEncoder(n, cache_folder="./model_cache", device="cpu") for n in MODELS}
    proc, vs = services.get_pdf_processor(), services.get_vector_store()

    skip = cc.benchmark_hashes()
    with zipfile.ZipFile(cc.ZIP) as z:
        names = sorted(n for n in z.namelist() if n.lower().endswith(".pdf"))
        cc.random.seed(0)
        cc.random.shuffle(names)
        picked = []
        for n in names:
            data = z.read(n)
            if cc.hashlib.sha256(data).hexdigest() not in skip and cc.english_text_pdf(data):
                picked.append((n, data))
            if len(picked) == cc.N_DOCS:
                break
    off, frag = [], []
    tmp = cc.HERE / "_tmp.pdf"
    for n, data in picked:
        tmp.write_bytes(data)
        chunks = proc.chunk_pages(proc.extract_with_pymupdf(str(tmp)), n, n)
        if not chunks:
            continue
        chat = str(uuid.uuid4())
        try:
            vs.add_chunks(vs.get_or_create_collection(chat), chunks)
            off += [best(models, chat, q) for q in cc.OFF]
            frag += [best(models, chat, q) for q in FRAGMENTS]
        finally:
            vs.delete_collection(chat)
    tmp.unlink(missing_ok=True)

    noise = off + frag
    cut = {}
    print(f"outside: {len(off)} off-topic + {len(frag)} fragments")
    for k in list(MODELS) + ["cosine"]:
        cut[k] = cc.pct([x[k] for x in noise], .9)
        print(f"  {k:40} p50 {cc.pct([x[k] for x in noise], .5):7.3f}  p90 (cutoff) {cut[k]:7.3f}  "
              f"fragments passing {sum(x[k] >= cut[k] for x in frag) / len(frag):.2f}")
    cut["cosine"] = settings.RELEVANCE_MIN_SIMILARITY

    s = System()
    qs = [q for q in run.load_jsonl("dude_questions.jsonl") if q["answer_type"] in ("extractive", "abstractive", "list/extractive")]
    real = []
    for d in run.load_jsonl("dude_docs.jsonl"):
        mine = [q for q in qs if q["doc_id"] == d["doc_id"]]
        if not mine:
            continue
        h = s.new_index()
        try:
            s.add_document(h, d["doc_id"], run.parse(s, run.ROOT / d["pdf"]))
            real += [best(models, h, q["question"]) for q in mine]
        finally:
            s.drop_index(h)
    (cc.HERE / "reranker_scores.json").write_text(json.dumps({"off": off, "frag": frag, "real": real}))
    print(f"benchmark: {len(real)} real questions")
    for k in list(MODELS) + ["cosine"]:
        print(f"  {k:40} cutoff {cut[k]:7.3f}  false refusals {sum(x[k] < cut[k] for x in real) / len(real):.3f}")


if __name__ == "__main__":
    main()
