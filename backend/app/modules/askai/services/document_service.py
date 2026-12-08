import logging
import re
import time
from typing import Dict, List, Tuple

import fitz
import pdfplumber
from llama_parse import LlamaParse, ResultType

from app.config import settings
from app.core import status
from app.core.global_stores import upload_jobs
from app.modules.askai.models.document import ProcessingStage

logger = logging.getLogger(__name__)


class Refused(Exception):
    """Shown to the visitor as is; not a bug, so not sent to Sentry."""


class PDFProcessor:
    job_id = None

    def __init__(self, embedding_model):
        self.embedding_model = embedding_model
        self.has_llamaparse = bool(settings.LLAMA_CLOUD_API_KEY)
        if self.has_llamaparse:
            self.llama_parser = LlamaParse(
                api_key=settings.LLAMA_CLOUD_API_KEY,
                result_type=ResultType.MD,
                parsing_instruction="Extract all text, tables, and structure.",
                num_workers=2,
                verbose=False,
                max_timeout=600,
            )

    @staticmethod
    def clean_text(text: str) -> str:
        # whitespace only, | and symbols are content
        if not text:
            return ""
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r" ?\n ?", "\n", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    def update_progress(self, stage: ProcessingStage, progress: float) -> None:
        if self.job_id in upload_jobs:
            upload_jobs[self.job_id].stage = stage
            upload_jobs[self.job_id].progress = progress

    @staticmethod
    def split_text(text: str, size: int, overlap: int) -> List[str]:
        # cuts on the last paragraph/line/sentence/word break and keeps line breaks, so table rows stay whole
        chunks, start, n = [], 0, len(text)
        while start < n:
            end = min(start + size, n)
            if end < n:
                window = text[start:end]
                for sep in ("\n\n", "\n", ". ", " "):
                    cut = window.rfind(sep)
                    if cut > size // 2:
                        end = start + cut + len(sep)
                        break
            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)
            if end >= n:
                break
            nxt = max(end - overlap, start + 1)
            line = text.find("\n", nxt, end - 1)
            if line != -1:
                nxt = line + 1
            else:
                while nxt < end and not text[nxt - 1].isspace():
                    nxt += 1
            start = nxt
        return chunks

    def _fit_embedder(self, chunk: str) -> List[str]:
        # only matters for short-window embedders (MiniLM: 256 tokens)
        limit = self.embedding_model.max_seq_length
        if len(chunk) < 50 or len(self.embedding_model.tokenizer(chunk)["input_ids"]) <= limit:
            return [chunk]
        return [x for part in self.split_text(chunk, len(chunk) // 2 + 1, 0) for x in self._fit_embedder(part)]

    def create_smart_chunks(self, text: str, curr_page_no: int, no_of_pages: int, metadata: Dict) -> List[Dict]:
        self.update_progress(ProcessingStage.CREATING_CHUNKS, (curr_page_no - 1) / max(no_of_pages, 1) * 100)
        pieces = [x for c in self.split_text(text, settings.CHUNK_SIZE, settings.CHUNK_OVERLAP) for x in self._fit_embedder(c)]
        return [{"content": p, "metadata": {**metadata, "chunk_index": i}} for i, p in enumerate(pieces)]

    def extract_with_llamaparse(self, pdf_path: str) -> Dict[int, str]:
        if not self.has_llamaparse:
            return {}
        try:
            self.update_progress(ProcessingStage.LLAMA_LOADING, 0)
            # LlamaParse keeps one httpx client tied to the first call's event loop, and every later call
            # dies with "Event loop is closed". Fresh client each time.
            if hasattr(self.llama_parser, "_aclient"):
                self.llama_parser._aclient = None
            # JSON, not load_data(): load_data() has no page numbers, so everything landed on page 1
            pages = [pg for job in self.llama_parser.get_json_result(pdf_path) for pg in job.get("pages", [])]
            result = {}
            for i, pg in enumerate(pages):
                text = self.clean_text(pg.get("md") or pg.get("text") or "")
                if text:
                    result[int(pg.get("page") or i + 1)] = text
            status.set_notice("scan", None)
            return result
        except Exception as e:
            logger.exception("LlamaParse failed")
            # todo: guessing out-of-credits from the wording. Check it against the real error the first time it happens
            out_of_credits = any(w in str(e).lower() for w in ("credit", "quota", "402"))
            status.set_notice("scan", status.SCAN_CREDITS if out_of_credits else status.SCAN_DOWN)
            return {}

    def extract_with_pymupdf(self, pdf_path: str) -> Dict[int, str]:
        self.update_progress(ProcessingStage.PYMUPDF_LOADING, 0)
        with fitz.open(pdf_path) as doc:
            return {i + 1: self.clean_text(t) for i, page in enumerate(doc) if (t := page.get_text()).strip()}

    def extract_tables(self, pdf_path: str) -> List[Dict]:
        tables = []
        try:  # tables are only a safety net, a pdfplumber crash shouldn't fail the upload
            with pdfplumber.open(pdf_path) as pdf:
                for page_num, page in enumerate(pdf.pages, start=1):
                    self.update_progress(ProcessingStage.EXTRACTING_TABLES, (page_num - 1) / len(pdf.pages) * 100)
                    for table_idx, table in enumerate(page.extract_tables() or []):
                        if len(table) < 2:
                            continue
                        text = f"Table {table_idx + 1} on page {page_num}:\n"
                        if table[0]:
                            text += "Headers: " + " | ".join(str(h) for h in table[0] if h) + "\n"
                        text += "".join(" | ".join(str(c) if c else "" for c in row) + "\n" for row in table[1:] if any(row))
                        tables.append({"content": self.clean_text(text), "page": page_num, "table_index": table_idx})
        except Exception:
            logger.exception("pdfplumber table extraction failed")
        return tables

    def chunk_pages(self, page_texts: Dict[int, str], doc_id: str, filename: str) -> List[Dict]:
        chunks: List[Dict] = []
        for page_num, text in page_texts.items():
            if text.strip():
                meta = {"doc_id": str(doc_id), "source": str(filename), "page": str(page_num), "type": "text", "doc_type": "pdf"}
                chunks.extend(self.create_smart_chunks(text, page_num, len(page_texts), meta))
        return chunks

    def chunk_tables(self, tables: List[Dict], doc_id: str, filename: str) -> List[Dict]:
        chunks: List[Dict] = []
        for t in tables:
            meta = {"doc_id": str(doc_id), "source": str(filename), "page": str(t["page"]), "type": "table", "doc_type": "pdf", "table_index": str(t.get("table_index", 0))}
            chunks.extend(self.create_smart_chunks(t["content"], 1, 1, meta))
        return chunks

    def extract(self, pdf_path: str, no_llamaparse: str = "") -> Tuple[str, Dict[int, str], List[Dict]]:
        # pdfplumber tables only when LlamaParse's page text is missing part of them, else they'd be indexed twice
        why = no_llamaparse or ("" if self.has_llamaparse else "Scanned pages can't be read on this server right now.")
        if not why:
            page_texts = self.extract_with_llamaparse(pdf_path)
            if page_texts:
                return "llamaparse", page_texts, [t for t in self.extract_tables(pdf_path) if not self._already_in(t, page_texts)]
            why = "The scan reader didn't respond. Try again in a minute."
        # a scan's own text layer is junk OCR or nothing. Refuse instead of indexing junk
        if self.scanned_pages(pdf_path):
            raise Refused(f"This PDF has scanned pages. {why}")
        page_texts = self.extract_with_pymupdf(pdf_path)
        return ("pymupdf" if page_texts else "none"), page_texts, self.extract_tables(pdf_path)

    @staticmethod
    def scanned_pages(pdf_path: str) -> List[int]:
        # scan = an image over half the page and under 20 visible chars. Scanner OCR is invisible text (render
        # mode 3). Designed pages with a full-page background image still have visible text, so they pass.
        with fitz.open(pdf_path) as doc:
            return [i + 1 for i, page in enumerate(doc)
                    if any(abs(r) >= 0.5 * abs(page.rect) for img in page.get_images() for r in page.get_image_rects(img[0]))
                    and sum(len(span["chars"]) for span in page.get_texttrace() if span["type"] != 3) < 20]

    @staticmethod
    def _words(text: str) -> set:
        return set(re.findall(r"\w+", text.lower()))

    def _already_in(self, table: Dict, page_texts: Dict[int, str]) -> bool:
        # over 10% of the table's words missing from the page means LlamaParse dropped something
        body = table["content"].split("\n", 1)[-1].replace("Headers:", "")
        words = self._words(body)
        if not words:
            return True
        return len(words & self._words(page_texts.get(table["page"], ""))) / len(words) >= 0.9

    def process_pdf(self, job_id: str, pdf_path: str, doc_id: str, filename: str, no_llamaparse: str = "") -> Tuple[List[Dict], Dict]:
        self.job_id = job_id
        start = time.time()
        engine, page_texts, tables = self.extract(pdf_path, no_llamaparse)
        if not page_texts:
            raise Refused("No text could be read from this PDF. It may be empty, or images without readable text.")
        chunks = self.chunk_pages(page_texts, doc_id, filename) + self.chunk_tables(tables, doc_id, filename)
        if len(chunks) > settings.MAX_CHUNKS_PER_DOCUMENT:  # refuse, never index half a document
            raise Refused(f"This PDF has more text than one document can hold here ({len(chunks)} pieces, the limit is {settings.MAX_CHUNKS_PER_DOCUMENT}). Try a shorter one.")
        return chunks, {"total_chunks": len(chunks), "pages": len(page_texts), "tables": len(tables), "processing_time": time.time() - start}
