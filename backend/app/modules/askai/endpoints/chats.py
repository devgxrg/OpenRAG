from typing import List
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Body, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.errors import CHAT_GONE
from app.core.limits import get_session_id, limit_messages
from app.db.database import get_db_session
from app.modules.askai.models.chat import ChatMetadata, Message, NewMessageRequest, NewMessageResponse
from app.modules.askai.services import chat_service, rag_service

router = APIRouter()


@router.get("/chats", response_model=List[ChatMetadata], tags=["AskAI - Chats"])
def get_chats(db: Session = Depends(get_db_session), sid: str = Depends(get_session_id)):
    return chat_service.get_all_chats(db, sid)


@router.post("/chats", response_model=ChatMetadata, status_code=status.HTTP_201_CREATED, tags=["AskAI - Chats"])
def create_chat(db: Session = Depends(get_db_session), sid: str = Depends(get_session_id)):
    return chat_service.create_new_chat(db, sid)


@router.get("/chats/{chat_id}", response_model=List[Message], tags=["AskAI - Chats"])
def get_chat(chat_id: UUID, db: Session = Depends(get_db_session), sid: str = Depends(get_session_id)):
    messages = chat_service.get_chat_messages(db, chat_id, sid)
    if messages is None:
        raise HTTPException(status_code=404, detail=CHAT_GONE)
    return messages


@router.delete("/chats/{chat_id}", tags=["AskAI - Chats"])
def delete_chat(chat_id: UUID, db: Session = Depends(get_db_session), sid: str = Depends(get_session_id)):
    if not chat_service.delete_chat_by_id(db, chat_id, sid):
        raise HTTPException(status_code=404, detail=CHAT_GONE)
    return {"message": "Chat deleted successfully"}


@router.post("/chats/{chat_id}/messages", response_model=NewMessageResponse, tags=["AskAI - Chats"])
def send_message(chat_id: UUID, background_tasks: BackgroundTasks, payload: NewMessageRequest = Body(...), db: Session = Depends(get_db_session), sid: str = Depends(get_session_id)):
    message = payload.message.strip()
    if not message:
        raise HTTPException(status_code=400, detail="Type a question first.")
    limit_messages(sid)
    try:
        result = rag_service.send_message_to_chat(db, chat_id, sid, message)
    except rag_service.ChatFull as e:
        raise HTTPException(status_code=429, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    if result.pop("first"):  # better title in the background, after the answer has gone
        background_tasks.add_task(rag_service.better_title, chat_id, sid, message)
    return result
