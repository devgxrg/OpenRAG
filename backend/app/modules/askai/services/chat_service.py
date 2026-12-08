import logging
from datetime import datetime, timedelta
from typing import List, Tuple
from uuid import UUID

from sqlalchemy.orm import Session

from app.config import settings
from app.core.errors import CHAT_GONE
from app.core.services import get_vector_store
from app.modules.askai.db.models import Chat, Document
from app.modules.askai.db.repository import ChatRepository, DocumentRepository
from app.modules.askai.models.chat import ChatMetadata, Message
from app.modules.askai.services import sample_seed

logger = logging.getLogger(__name__)


def _to_metadata(chat) -> ChatMetadata:
    return ChatMetadata(id=chat.id, title=chat.title)


def get_all_chats(db: Session, owner_id: str) -> List[ChatMetadata]:
    return [_to_metadata(c) for c in ChatRepository(db).get_all(owner_id)]


def create_new_chat(db: Session, owner_id: str) -> ChatMetadata:
    repo = ChatRepository(db)
    return _to_metadata(repo.create(title="New chat", owner_id=owner_id))


def get_chat_messages(db: Session, chat_id: UUID, owner_id: str) -> List[Message] | None:
    chat = ChatRepository(db).get_by_id(chat_id, owner_id)
    if not chat:
        return None
    return [Message(id=m.id, text=m.text, sender=m.sender, timestamp=m.timestamp, **(m.details or {}))
            for m in sorted(chat.messages, key=lambda m: m.timestamp)]


def delete_chat_by_id(db: Session, chat_id: UUID, owner_id: str) -> bool:
    repo = ChatRepository(db)
    chat = repo.get_by_id(chat_id, owner_id)
    if not chat:
        return False
    _delete(db, chat)
    return True


def _delete(db: Session, chat) -> None:
    chat_id = chat.id
    ChatRepository(db).delete(chat)
    try:
        get_vector_store().delete_collection(str(chat_id))
    except Exception:
        logger.exception("Could not delete the vector collection of chat %s", chat_id)
    # a PDF no chat uses any more goes too; only the samples stay
    keep = sample_seed.hashes()
    for doc in db.query(Document).filter(~Document.chats.any()).all():
        if doc.file_hash not in keep:
            db.delete(doc)
    db.commit()


def delete_expired(db: Session) -> int:
    cutoff = datetime.now() - timedelta(days=settings.RETENTION_DAYS)
    old = db.query(Chat).filter(Chat.updated_at < cutoff).all()
    for chat in old:
        _delete(db, chat)
    return len(old)


def remove_document_from_chat(db: Session, chat_id: UUID, owner_id: str, pdf_name: str) -> Tuple[bool, str]:
    chat = ChatRepository(db).get_by_id(chat_id, owner_id)
    if not chat:
        return False, CHAT_GONE

    doc_repo = DocumentRepository(db)
    doc = doc_repo.find_by_filename_for_chat(chat_id, pdf_name)
    if not doc:
        return False, f"{pdf_name} is no longer in this chat. Reload the page to see its current documents."

    doc_id = str(doc.id)
    doc_repo.remove_document_from_chat(chat, doc)

    try:
        get_vector_store().delete_by_doc_id(str(chat_id), doc_id)
    except Exception:
        logger.exception("Could not delete the vectors of %s in chat %s", pdf_name, chat_id)
    return True, "PDF removed successfully"
