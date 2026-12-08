"""The only benchmark file that isn't frozen; it changes with the app. It may only call the app's own pipeline
code: anything here that makes the system look better than it is in the app is cheating.

What run.py calls (pages are 0-based):
    info()                          -> dict describing the configuration being measured
    parser_id()                     -> str, changes whenever parsing could change (cache key)
    parse_pdf(path)                 -> {"pages": [text per page], ...}  (JSON-serialisable)
    new_index() / drop_index(h)
    add_document(h, doc_id, parsed) index a parsed PDF exactly as the app does
    add_pages(h, doc_id, pages)     index given page texts (true-text track)
    retrieve(h, question, k)        -> [{"doc_id", "page", "text"}] best first
    answer(h, question)             -> {"answers": [str] ([] = abstain), "reply": str, "contexts": [...]}
                                       raise on infrastructure errors (they are counted, not scored as abstain)
"""
import hashlib
import json
import subprocess
import uuid
from pathlib import Path

import fitz
from llama_index.core.schema import Document

from app.config import settings
from app.core import services
from app.modules.askai.services import document_service, rag_service, retrieval

# changing this means re-fetching everything from LlamaParse, ~5,400 credits
PARSE_CACHE_ID = "llamaparse-1"
RAW = Path(__file__).resolve().parent / "data/cache/llamaparse_raw" / PARSE_CACHE_ID


def raw_path(pdf: Path) -> Path:
    h = hashlib.sha256(Path(pdf).read_bytes()).hexdigest()
    return RAW / f"{h}.json"


class SavedLlamaParse:
    # Replays saved responses, never calls the API. SystemExit because the app's `except Exception` would
    # swallow anything else and quietly fall back to PyMuPDF.

    def __init__(self, live):
        self.live = live

    def _saved(self, path) -> dict:
        f = raw_path(Path(path))
        if not f.exists():
            raise SystemExit(f"No saved LlamaParse response for {path}. Fetching costs credits: "
                             "run `python -m benchmark.llamaparse_raw --fetch` manually.")
        return json.loads(f.read_text())

    def load_data(self, path):
        docs = [Document(text=self._saved(path)["markdown"], metadata={})]
        return self.live._get_sub_docs(docs) if self.live.split_by_page else docs

    def get_json_result(self, path):
        raw = self._saved(path)
        return [dict(raw["json"], job_id=raw["job_id"], file_path=str(path))]


class System:
    def __init__(self):
        self.proc = services.get_pdf_processor()
        self.vs = services.get_vector_store()
        if self.proc.has_llamaparse:
            self.proc.llama_parser = SavedLlamaParse(self.proc.llama_parser)

    def info(self) -> dict:
        git = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        dirty = bool(subprocess.run(["git", "status", "--porcelain", "--", "app"], capture_output=True, text=True).stdout.strip())
        return {
            "system": "chatbot-memory askai (current pipeline)",
            "git_commit": git, "app_dirty": dirty,
            "parser": "LlamaParse (JSON pages) -> PyMuPDF, + pdfplumber tables LlamaParse missed",
            "pymupdf": fitz.VersionBind,
            "llamaparse_enabled": bool(self.proc.has_llamaparse),
            "embedding_model": settings.EMBEDDING_MODEL, "vector_store": "Weaviate",
            "chunk_size": settings.CHUNK_SIZE, "chunk_overlap": settings.CHUNK_OVERLAP, "top_k": settings.RAG_TOP_K,
            "llm": "none (search-only answers)", "retrieval": "hybrid BM25 + dense, ranked fusion",
            "relevance_min_similarity": settings.RELEVANCE_MIN_SIMILARITY,
        }

    def parser_id(self) -> str:
        # a change to document_service.py rebuilds the derived parses for free; LlamaParse itself is replayed
        if not self.proc.has_llamaparse:
            raise RuntimeError("LLAMA_CLOUD_API_KEY missing: refusing to fill the parse cache with fallback parses")
        code = hashlib.sha256(Path(document_service.__file__).read_bytes()).hexdigest()[:12]
        return f"{PARSE_CACHE_ID}-{code}-mu{fitz.VersionBind}"

    def parse_pdf(self, path: Path) -> dict:
        self.proc.job_id = None
        path = str(path)
        engine, page_texts, tables = self.proc.extract(path)
        n = fitz.open(path).page_count
        pages = [page_texts.get(i + 1, "") for i in range(n)]
        for t in tables:
            if 1 <= t["page"] <= n:
                pages[t["page"] - 1] = (pages[t["page"] - 1] + "\n\n" + t["content"]).strip()
        return {"engine": engine, "pages": pages,
                "page_texts": {str(k): v for k, v in page_texts.items()}, "tables": tables}

    def new_index(self) -> str:
        chat_id = str(uuid.uuid4())
        self.vs.get_or_create_collection(chat_id)
        return chat_id

    def drop_index(self, h: str) -> None:
        self.vs.delete_collection(h)

    def _add(self, h: str, chunks: list) -> None:
        self.vs.add_chunks(self.vs.get_or_create_collection(h), chunks[: settings.MAX_CHUNKS_PER_DOCUMENT])

    def add_document(self, h: str, doc_id: str, parsed: dict) -> None:
        page_texts = {int(k): v for k, v in parsed["page_texts"].items()}
        chunks = self.proc.chunk_pages(page_texts, doc_id, doc_id)
        chunks += self.proc.chunk_tables(parsed["tables"], doc_id, doc_id)
        self._add(h, chunks)

    def add_pages(self, h: str, doc_id: str, pages: list) -> None:
        page_texts = {i + 1: self.proc.clean_text(p) for i, p in enumerate(pages) if p.strip()}
        self._add(h, self.proc.chunk_pages(page_texts, doc_id, doc_id))

    @staticmethod
    def _page(meta_page) -> int | None:
        return int(meta_page) - 1 if str(meta_page).isdigit() else None

    def retrieve(self, h: str, question: str, k: int) -> list:
        return [{"doc_id": m["doc_id"], "page": self._page(m["page"]), "text": m["content"]} for m in retrieval.search(h, question, k)]

    def answer(self, h: str, question: str) -> dict:
        # no LLM here, it isn't benchmarked. Abstains exactly when the app would say "not found".
        hits = rag_service.find_passages(h, question)
        contexts = [{"doc_id": m["doc_id"], "page": self._page(m["page"]), "text": m["content"]} for m in hits]
        reply = "\n\n".join(c["text"] for c in contexts)
        return {"answers": [reply] if hits else [], "reply": reply, "contexts": contexts}
