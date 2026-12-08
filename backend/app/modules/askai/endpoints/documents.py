import json
import os
import stat
import tempfile
import uuid

import fitz
from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Path, UploadFile, status
from sqlalchemy.orm import Session

from app.config import settings
from app.core.global_stores import upload_jobs
from app.core.errors import CHAT_GONE
from app.core.limits import get_session_id, limit_uploads
from app.core.status import notices as current_notices
from app.db.database import get_db_session
from app.modules.askai.db.models import Chat as SQLChat
from app.modules.askai.db.repository import ChatRepository
from app.modules.askai.models.document import (
    ChatDocumentsResponse, DocumentMetadata, ProcessingStage, ProcessingStatus, UploadAcceptedResponse, UploadJob,
)
from app.modules.askai.services import chat_service
from app.modules.askai.services.document_processing_service import process_uploaded_pdf
from app.modules.askai.services.sample_seed import SAMPLES_DIR

router = APIRouter()


def _owned_chat(db: Session, chat_id: uuid.UUID, sid: str) -> SQLChat:
    chat = ChatRepository(db).get_by_id(chat_id, sid)
    if not chat:
        raise HTTPException(status_code=404, detail=CHAT_GONE)
    return chat


SAMPLES = {s["id"]: s for s in json.loads((SAMPLES_DIR / "samples.json").read_text())}


def _start_processing(db: Session, chat_id: uuid.UUID, sid: str, filename: str, content: bytes, background_tasks: BackgroundTasks) -> dict:
    chat = _owned_chat(db, chat_id, sid)
    if len(chat.documents) >= settings.MAX_PDFS_PER_CHAT:
        raise HTTPException(status_code=400, detail=f"This chat already has {settings.MAX_PDFS_PER_CHAT} PDFs, the most it can hold. Start a new chat for more.")
    if any(d.filename == filename for d in chat.documents):
        raise HTTPException(status_code=400, detail=f"{filename} is already in this chat.")
    if len(content) > settings.MAX_PDF_SIZE_MB * 1024 * 1024:
        raise HTTPException(status_code=400, detail=f"This PDF is over {settings.MAX_PDF_SIZE_MB} MB. Try a smaller file.")
    try:
        with fitz.open(stream=content, filetype="pdf") as doc:
            pages = doc.page_count
    except Exception:
        raise HTTPException(status_code=400, detail="This file can't be read as a PDF.")
    if pages > settings.MAX_PDF_PAGES:
        raise HTTPException(status_code=400, detail=f"This PDF has {pages} pages; this free demo takes up to {settings.MAX_PDF_PAGES}. Try a shorter one or split it.")
    limit_uploads(sid)

    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        tmp.write(content)
        temp_path = tmp.name
    os.chmod(temp_path, stat.S_IRUSR | stat.S_IWUSR)

    job_id = str(uuid.uuid4())
    upload_jobs[job_id] = UploadJob(
        job_id=job_id, status=ProcessingStatus.QUEUED, chat_id=str(chat_id), filename=filename,
        progress=0, stage=ProcessingStage.NOT_PROCESSING,
    )
    background_tasks.add_task(process_uploaded_pdf, temp_path, str(chat_id), sid, filename, job_id)
    return {"job_id": job_id}


@router.post("/chats/{chat_id}/upload-pdf", response_model=UploadAcceptedResponse, status_code=status.HTTP_202_ACCEPTED, tags=["AskAI - Documents"])
async def upload_pdf(
    chat_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db_session),
    sid: str = Depends(get_session_id),
    pdf: UploadFile = File(..., alias="pdf"),
):
    filename = pdf.filename or "unknown-file.pdf"
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files can be added.")
    return _start_processing(db, chat_id, sid, filename, await pdf.read(), background_tasks)


@router.get("/status", tags=["AskAI - Documents"])
def service_status():
    return {"notices": current_notices()}


@router.get("/samples", tags=["AskAI - Documents"])
def list_samples():
    return list(SAMPLES.values())


@router.post("/chats/{chat_id}/samples/{sample_id}", response_model=UploadAcceptedResponse, status_code=status.HTTP_202_ACCEPTED, tags=["AskAI - Documents"])
def add_sample(chat_id: uuid.UUID, sample_id: str, background_tasks: BackgroundTasks, db: Session = Depends(get_db_session), sid: str = Depends(get_session_id)):
    sample = SAMPLES.get(sample_id)
    if not sample:
        raise HTTPException(status_code=404, detail="That sample isn't available any more. Reload the page to see the current ones.")
    return _start_processing(db, chat_id, sid, sample["file"], (SAMPLES_DIR / sample["file"]).read_bytes(), background_tasks)


@router.get("/upload-status/{job_id}", tags=["AskAI - Documents"])
def get_upload_status(
    job_id: str = Path(..., description="The ID of the upload job"),
    db: Session = Depends(get_db_session),
    sid: str = Depends(get_session_id),
):
    job = upload_jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="This upload's progress was lost because the server restarted. Add the PDF again.")
    _owned_chat(db, uuid.UUID(job.chat_id), sid)
    return job


@router.get("/chats/{chat_id}/docs", response_model=ChatDocumentsResponse, tags=["AskAI - Documents"])
def get_chat_docs(chat_id: uuid.UUID, db: Session = Depends(get_db_session), sid: str = Depends(get_session_id)):
    chat = _owned_chat(db, chat_id, sid)
    return {"pdfs": [DocumentMetadata(name=d.filename, chunks=len(d.chunks), status=d.status) for d in chat.documents]}


@router.delete("/chats/{chat_id}/pdfs/{pdf_name}", tags=["AskAI - Documents"])
def delete_chat_pdf(chat_id: uuid.UUID, pdf_name: str, db: Session = Depends(get_db_session), sid: str = Depends(get_session_id)):
    ok, message = chat_service.remove_document_from_chat(db, chat_id, sid, pdf_name)
    if not ok:
        raise HTTPException(status_code=404, detail=message)
    return {"message": message, "chat_id": str(chat_id), "pdf_name": pdf_name}
