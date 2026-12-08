# The most a reranker could add: right page in the top 20 but not in the top 6 the answer uses.
# Pooled index of 100 documents, harder than a real chat. Output in rerank_headroom.txt.
import sys

sys.path.insert(0, ".")
from benchmark import run
from benchmark.adapter import System
from benchmark.scoring.text_metrics import contains_answer

DEPTHS = (5, 6, 10, 20)
s = System()
docs = run.load_jsonl("dude_docs.jsonl")
h = s.new_index()
try:
    for d in docs:
        s.add_document(h, d["doc_id"], run.parse(s, run.ROOT / d["pdf"]))
    page = {k: [] for k in DEPTHS}
    ans = {k: [] for k in DEPTHS}
    for q in run.load_jsonl("dude_questions.jsonl"):
        if q["answer_type"] not in ("extractive", "list/extractive"):
            continue
        hits = [x for x in s.retrieve(h, q["question"], max(DEPTHS)) if (x.get("text") or "").strip()]
        for k in DEPTHS:
            own = [x for x in hits[:k] if x["doc_id"] == q["doc_id"]]
            ans[k].append(contains_answer(q["answer_type"], q["answers"], " ".join(x["text"] for x in own)))
            if q["evidence_pages"]:
                page[k].append(any(x["page"] in q["evidence_pages"] for x in own))
finally:
    s.drop_index(h)

for k in DEPTHS:
    print(f"top-{k:<2} page_hit {sum(page[k]) / len(page[k]):.3f}  answer_in_context {sum(ans[k]) / len(ans[k]):.3f}")
print(f"questions {len(ans[5])}, page-labelled {len(page[5])}")
