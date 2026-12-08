# The only search path. The app and the benchmark both go through here, so what's measured is what runs.
# Hybrid because keywords catch exact IDs, numbers and names that a small embedding model blurs.
from typing import Dict, List

import numpy as np
from weaviate.classes.query import HybridFusion

from app.core.services import get_vector_store

ALPHA = 0.5


def search(chat_id: str, query: str, k: int) -> List[Dict]:
    vs = get_vector_store()
    collection = vs.get_or_create_collection(str(chat_id))
    model = vs.embedding_model
    prompt = "query" if "query" in (getattr(model, "prompts", None) or {}) else None
    qv = model.encode([query], prompt_name=prompt, normalize_embeddings=True)[0]
    response = collection.query.hybrid(
        query=query, vector=qv.tolist(), alpha=ALPHA, fusion_type=HybridFusion.RANKED,
        limit=k, include_vector=True,
    )
    hits, seen = [], set()
    for obj in response.objects:
        p = obj.properties
        content = p.get("content", "")
        if content[:100] in seen:  # same text twice: repeated boilerplate, or one file added under two names
            continue
        seen.add(content[:100])
        v = obj.vector.get("default") if isinstance(obj.vector, dict) else obj.vector
        sim = float(np.dot(qv, np.asarray(v))) if v is not None else 0.0
        hits.append({**{f: p.get(f) for f in ("content", "source", "page", "doc_id", "type", "doc_type")}, "similarity": sim})
    return hits
