from datetime import datetime
from typing import List, Optional
from uuid import UUID
from pydantic import BaseModel

class Route(BaseModel):
    searched: int
    best: Optional[float] = None
    gate: float
    found: bool
    follow_up: List[str] = []
    model: Optional[str] = None
    backup: bool = False
    unsupported: int = 0

class ChatMetadata(BaseModel):
    id: UUID
    title: str

class NewMessageRequest(BaseModel):
    message: str

class Source(BaseModel):
    id: int
    source: str
    location: str
    doc_type: str
    content_type: str
    content: str
    full_content: str
    page: Optional[str] = None

class NewMessageResponse(BaseModel):
    reply: str
    sources: List[Source]
    route: Optional[Route] = None


class Message(BaseModel):
    id: UUID
    text: str
    sender: str
    timestamp: datetime
    sources: List[Source] = []
    route: Optional[Route] = None
