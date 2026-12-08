import logging
import os
from datetime import datetime
from uuid import UUID, uuid4

import fitz
import sentry_sdk

from app.config import settings
from app.core import errors, limits, services
from app.core.global_stores import upload_jobs
from app.db.database import SessionLocal
from app.modules.askai.db.models import Document, DocumentChunk
from app.modules.askai.db.repository import ChatRepository, DocumentRepository
from app.modules.askai.models.document import ProcessingStage, ProcessingStatus
from app.modules.askai.services.document_service import Refused
from app.utils import get_file_hash

logger = logging.getLogger(__name__)


def process_uploaded_pdf(temp_path: str, chat_id_str: str, owner_id: str, filename: str, job_id: str):
    job = upload_jobs.get(job_id)
    if not job:
        return
    job.status = ProcessingStatus.PROCESSING
    job.stage = ProcessingStage.EXTRACTING_CONTENT

    db = SessionLocal()
    doc_id = None  # set before vectors are written, so a failure can remove them
    try:
        pdf_processor = services.get_pdf_processor()
        vector_store = services.get_vector_store()
        doc_repo = DocumentRepository(db)
        chat = ChatRepository(db).get_by_id(UUID(chat_id_str), owner_id)
        if not chat:
            raise Refused("The chat was deleted before this PDF finished processing.")

        file_hash = get_file_hash(temp_path)
        existing = doc_repo.get_by_hash(file_hash)
        if existing:
            if existing not in chat.documents:
                # vectors before the link: a linked document has to be searchable
                doc_id = existing.id
                collection = vector_store.get_or_create_collection(chat_id_str)
                vector_store.add_chunks(collection, [{"content": c.content, "metadata": c.chunk_metadata} for c in existing.chunks])
                chat.documents.append(existing)
                db.commit()
        else:
            doc_id = uuid4()
            no_llamaparse = ""
            if pdf_processor.has_llamaparse:
                with fitz.open(temp_path) as pdf:
                    if not limits.reserve_parse_pages(pdf.page_count):
                        sentry_sdk.capture_message(f"LlamaParse daily allowance ({settings.LLAMAPARSE_PAGES_PER_DAY} pages) used up", level="warning")
                        no_llamaparse = "Today's scan-reading allowance is used up. PDFs with selectable text still work; scanned ones will work again tomorrow."
            chunks, stats = pdf_processor.process_pdf(job_id, temp_path, str(doc_id), filename, no_llamaparse)

            job.stage = ProcessingStage.ADDING_TO_VECTOR_STORE
            vector_store.add_chunks(vector_store.get_or_create_collection(chat_id_str), chunks)

            job.stage = ProcessingStage.SAVING_METADATA
            doc_repo.add_document_to_chat(chat, Document(
                id=doc_id, filename=filename, file_hash=file_hash, file_size=os.path.getsize(temp_path),
                uploaded_at=datetime.now(), processing_stats=stats,
                chunks=[DocumentChunk(content=c["content"], chunk_metadata=c["metadata"]) for c in chunks],
            ))
        job.status = ProcessingStatus.FINISHED
        job.progress = 100

    except Exception as e:
        if isinstance(e, Refused):
            job.error = str(e)
        else:
            logger.exception("Upload %s failed", job_id)
            sentry_sdk.capture_exception(e)
            explained = errors.explain(e)
            step = errors.STAGE_WORDS.get(job.stage.value, "processing it")
            job.error = (f"Something failed on the server while {step}. This has been reported; try adding it again in a few minutes."
                         if explained == errors.UNEXPECTED else explained)
        job.status = ProcessingStatus.FAILED
        if doc_id is not None:
            try:
                services.get_vector_store().delete_by_doc_id(chat_id_str, str(doc_id))
            except Exception:
                logger.exception("Could not remove vectors of failed upload %s", job_id)
    finally:
        db.close()
        if os.path.exists(temp_path):
            os.unlink(temp_path)
