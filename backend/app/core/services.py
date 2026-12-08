# One lock for all of these: two threads loading the embedding model at once leave it half built
# (torch "Cannot copy out of meta tensor"). Requests and background uploads run on different threads.
import threading
from typing import Optional

import weaviate

from app.config import settings
from app.db.vector_store import VectorStoreManager

_embedding_model = None
_vector_store: Optional[VectorStoreManager] = None
_weaviate_client = None
_pdf_processor = None
_lock = threading.RLock()


def get_embedding_model():
    global _embedding_model
    with _lock:
        if _embedding_model is None:
            from sentence_transformers import SentenceTransformer
            _embedding_model = SentenceTransformer(settings.EMBEDDING_MODEL, cache_folder="./model_cache", device=settings.EMBEDDING_DEVICE)
        return _embedding_model


def get_weaviate_client():
    global _weaviate_client
    with _lock:
        if _weaviate_client is None:
            _weaviate_client = weaviate.connect_to_local(
                host=settings.WEAVIATE_HOST, port=settings.WEAVIATE_PORT, grpc_port=settings.WEAVIATE_GRPC_PORT
            )
        return _weaviate_client


def close_weaviate_client():
    global _weaviate_client
    with _lock:
        if _weaviate_client is not None:
            _weaviate_client.close()
            _weaviate_client = None


def get_vector_store() -> VectorStoreManager:
    global _vector_store
    with _lock:
        if _vector_store is None:
            _vector_store = VectorStoreManager(get_weaviate_client(), get_embedding_model())
        return _vector_store


def get_pdf_processor():
    global _pdf_processor
    with _lock:
        if _pdf_processor is None:
            from app.modules.askai.services.document_service import PDFProcessor
            _pdf_processor = PDFProcessor(get_embedding_model())
        return _pdf_processor

