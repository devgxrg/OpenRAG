# Samples ship already parsed (samples/seed.json) so a fresh database never spends LlamaParse credits on them.
# If the pipeline changes how chunks are made: parse the samples once, then
#   venv/bin/python -m app.modules.askai.services.sample_seed
import json
from datetime import datetime
from pathlib import Path

from app.db.database import SessionLocal
from app.modules.askai.db.models import Document, DocumentChunk
from app.utils import get_file_hash

SAMPLES_DIR = Path(__file__).resolve().parents[4] / "samples"
SEED = SAMPLES_DIR / "seed.json"


def _sample_files() -> list[str]:
    return [s["file"] for s in json.loads((SAMPLES_DIR / "samples.json").read_text())]


def hashes() -> set:
    return {d["file_hash"] for d in json.loads(SEED.read_text())} if SEED.exists() else set()


def load() -> int:
    if not SEED.exists():
        return 0
    added = 0
    with SessionLocal() as db:
        for d in json.loads(SEED.read_text()):
            if db.query(Document).filter(Document.file_hash == d["file_hash"]).first():
                continue
            db.add(Document(
                id=d["id"], filename=d["filename"], file_hash=d["file_hash"], file_size=d["file_size"],
                uploaded_at=datetime.now(), processing_stats=d["processing_stats"],
                chunks=[DocumentChunk(content=c["content"], chunk_metadata=c["metadata"]) for c in d["chunks"]],
            ))
            added += 1
        db.commit()
    return added


def export() -> None:
    docs = []
    with SessionLocal() as db:
        for f in _sample_files():
            doc = db.query(Document).filter(Document.file_hash == get_file_hash(str(SAMPLES_DIR / f))).first()
            if not doc:
                raise SystemExit(f"{f} hasn't been parsed in this database yet: add it to a chat once, then re-run.")
            docs.append({
                "id": str(doc.id), "filename": doc.filename, "file_hash": doc.file_hash, "file_size": doc.file_size,
                "processing_stats": doc.processing_stats,
                "chunks": [{"content": c.content, "metadata": c.chunk_metadata} for c in doc.chunks],
            })
    SEED.write_text(json.dumps(docs, ensure_ascii=False, indent=1))
    print(f"Wrote {SEED.name}: {len(docs)} documents, {sum(len(d['chunks']) for d in docs)} chunks")


if __name__ == "__main__":
    export()
