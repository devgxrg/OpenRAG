# The LLM never sees chat history, only the passages and the question. Nothing relevant found: no LLM call.
# Follow-ups are a search problem: the message alone first, and only if nothing clears the gate, again with
# the previous 1-3 questions in front of it. A new-topic question never touches the history.
import re
from datetime import datetime
from typing import Dict, List
from uuid import UUID

from sqlalchemy.orm import Session

from app.config import settings
from app.core.errors import CHAT_GONE
from app.modules.askai.db.models import Chat as SQLChat
from app.modules.askai.db.repository import ChatRepository
from app.modules.askai.services import attribution, llm, retrieval

NOT_FOUND_REPLY = "I couldn't find anything about that in your documents."
NO_DOCS_REPLY = "Upload a PDF to this chat first, then ask about it."
FALLBACK_INTRO = "The language model is unavailable right now, so here are the most relevant passages from your documents:"
FALLBACK_PASSAGES = 3
FOLLOW_UP_DEPTH = 3


class ChatFull(Exception):
    pass


SYSTEM_PROMPT = """You turn the passages given with each question into a clear, well-structured answer.

Rules:
1. Use only what the passages say. Add nothing else.
2. Write no citation markers or passage numbers; sources are attached afterwards.
3. Short, plain sentences, one fact each. Use markdown lists or tables when they make the answer clearer, and quote figures exactly as written."""


def find_passages(chat_id, query: str) -> List[Dict]:
    hits = retrieval.search(str(chat_id), query, settings.RAG_TOP_K)
    if not hits or max(h["similarity"] for h in hits) < settings.RELEVANCE_MIN_SIMILARITY:
        return []
    return hits


def search_with_follow_up(chat_id, history, message: str):
    hits = find_passages(chat_id, message)
    if hits:
        return hits, []
    earlier = [m.text for m in history if m.sender == "user"][-FOLLOW_UP_DEPTH:]
    for n in range(1, len(earlier) + 1):
        hits = find_passages(chat_id, " ".join(earlier[-n:] + [message]))
        if hits:
            return hits, earlier[-n:]
    return [], []


def _sources(hits: List[Dict]) -> List[Dict]:
    out = []
    for n, h in enumerate(hits, 1):
        location = f"Page {h.get('page') or 'unknown'}" + (", Table" if h.get("type") == "table" else "")
        out.append({
            "id": n, "source": h.get("source") or "Unknown", "location": location, "doc_type": h.get("doc_type"),
            "content_type": h.get("type"), "content": h["content"][:800], "full_content": h["content"],
            "page": h.get("page") or "unknown",
        })
    return out


def _user_prompt(sources: List[Dict], question: str, earlier: List[str]) -> str:
    passages = "\n\n".join(f"From {s['source']}, {s['location']}:\n{s['full_content']}" for s in sources)
    context = "Follow-up to: " + " / ".join(earlier) + "\n" if earlier else ""
    return f"Passages:\n{passages}\n\n{context}Question: {question}"


def _extractive(sources: List[Dict]) -> str:
    quoted = "\n\n".join(
        f"**[{s['id']}] {s['source']}, {s['location']}**\n\n" + "\n".join(f"> {line}" for line in s["full_content"].splitlines())
        for s in sources[:FALLBACK_PASSAGES]
    )
    return f"{FALLBACK_INTRO}\n\n{quoted}"


TITLE_PROMPT = """Write a short title (3 to 6 words) for a chat about the documents named below, which starts with the question below.
Reply with the title only: no quotes, no full stop."""


def better_title(chat_id: UUID, owner_id: str, first_message: str) -> None:
    from app.db.database import SessionLocal
    db = SessionLocal()
    try:
        repo = ChatRepository(db)
        chat = repo.get_by_id(chat_id, owner_id)
        if not chat or chat.title != _title(first_message):
            return
        docs = ", ".join(d.filename for d in chat.documents) or "none yet"
        phrased = llm.phrase([{"role": "system", "content": TITLE_PROMPT},
                              {"role": "user", "content": f"Documents: {docs}\nQuestion: {first_message}"}])
        title = (phrased[0] if phrased else "").strip().strip('"\'“”').rstrip(".")
        if title and "\n" not in title and len(title) <= 60:
            # conditional update: the chat can be deleted while the LLM is thinking
            db.query(SQLChat).filter(SQLChat.id == chat_id, SQLChat.title == _title(first_message)).update(
                {"title": title, "updated_at": datetime.now()}, synchronize_session=False)
            db.commit()
    finally:
        db.close()


def _title(message: str) -> str:
    words = message.split()
    title = " ".join(words[:8])
    return (title[:57] + "...") if len(title) > 60 else title + ("..." if len(words) > 8 else "")


def send_message_to_chat(db: Session, chat_id: UUID, owner_id: str, user_message: str) -> Dict:
    chat_repo = ChatRepository(db)
    chat = chat_repo.get_by_id(chat_id, owner_id)
    if not chat:
        raise ValueError(CHAT_GONE)
    is_first_message = len(chat.messages) == 0
    if sum(m.sender == "user" for m in chat.messages) >= settings.MAX_QUESTIONS_PER_CHAT:
        raise ChatFull(f"This chat has reached its {settings.MAX_QUESTIONS_PER_CHAT}-question limit. Start a new chat to keep going.")

    ordered = sorted(chat.messages, key=lambda m: m.timestamp)
    hits, earlier = search_with_follow_up(chat_id, ordered, user_message) if chat.documents else ([], [])
    sources = _sources(hits)
    route = _route(chat_id, user_message, hits, earlier) if chat.documents else None
    if not sources:
        reply = NOT_FOUND_REPLY if chat.documents else NO_DOCS_REPLY
    else:
        messages = [{"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": _user_prompt(sources, user_message, earlier)}]
        phrased = llm.phrase(messages)
        if phrased:
            reply, route["unsupported"] = attribution.attribute(phrased[0], sources)
            route["model"] = phrased[1]
            route["backup"] = phrased[1] != llm.MODELS[0][0]
        else:
            reply = _extractive(sources)
        reply, sources = _cited_only(reply, sources)

    chat_repo.add_message(chat, sender="user", text=user_message)
    chat_repo.add_message(chat, sender="bot", text=reply, details={"sources": sources, "route": route})
    if is_first_message:
        chat_repo.rename(chat, _title(user_message))
    db.commit()
    return {"reply": reply, "sources": sources, "route": route, "first": is_first_message}


def _cited_only(reply: str, sources: List[Dict]):
    order = list(dict.fromkeys(int(n) for n in re.findall(r"\[(\d+)\]", reply)))
    by_id = {s["id"]: s for s in sources}
    order = [n for n in order if n in by_id]
    new = {old: i for i, old in enumerate(order, 1)}
    reply = re.sub(r"\[(\d+)\]", lambda m: f"[{new[int(m.group(1))]}]" if int(m.group(1)) in new else m.group(0), reply)
    return reply, [{**by_id[old], "id": new[old]} for old in order]


def _route(chat_id, message: str, hits: List[Dict], earlier: List[str]) -> Dict:
    # nothing cleared the gate: search once more just to show how close it came
    found = bool(hits)
    if not found:
        hits = retrieval.search(str(chat_id), message, settings.RAG_TOP_K)
    best = max((h["similarity"] for h in hits), default=None)
    return {"searched": len(hits), "best": round(best, 3) if best is not None else None,
            "gate": settings.RELEVANCE_MIN_SIMILARITY, "found": found, "follow_up": earlier, "model": None, "backup": False, "unsupported": 0}
