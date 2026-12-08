from enum import Enum
from typing import List, Optional

from pydantic import BaseModel


class DocumentMetadata(BaseModel):
    name: str
    chunks: int
    status: str


class ProcessingStatus(Enum):
    QUEUED = "queued"
    PROCESSING = "processing"
    FINISHED = "finished"
    FAILED = "failed"


class ProcessingStage(Enum):
    NOT_PROCESSING = "not_processing"
    LLAMA_LOADING = "llama_loading"
    PYMUPDF_LOADING = "pymupdf_loading"
    EXTRACTING_CONTENT = "extracting_content"
    EXTRACTING_TABLES = "extracting_tables"
    CREATING_CHUNKS = "creating_chunks"
    ADDING_TO_VECTOR_STORE = "adding_to_vector_store"
    SAVING_METADATA = "saving_metadata"


class UploadJob(BaseModel):
    job_id: str
    filename: str
    chat_id: str
    status: ProcessingStatus
    stage: ProcessingStage
    progress: float
    error: Optional[str] = None


class ChatDocumentsResponse(BaseModel):
    pdfs: List[DocumentMetadata]


class UploadAcceptedResponse(BaseModel):
    job_id: str
