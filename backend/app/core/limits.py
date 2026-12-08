import time
import uuid
from collections import defaultdict, deque

from fastapi import Header, HTTPException
from sqlalchemy import text

from app.config import settings


def get_session_id(x_session_id: str = Header(...)) -> str:
    # no accounts: a visitor is a random UUID the browser keeps in localStorage
    try:
        return str(uuid.UUID(x_session_id))
    except ValueError:
        raise HTTPException(status_code=400, detail="Your browser sent an invalid session ID. Clear this site's data and reload the page.")


# todo: in memory, so one process only. Move to Postgres before running more than one worker.
_hits: dict[tuple[str, str], deque] = defaultdict(deque)


def check_limit(session_id: str, action: str, max_hits: int, window_s: int, done: str, again: str) -> None:
    now = time.time()
    q = _hits[(session_id, action)]
    while q and now - q[0] > window_s:
        q.popleft()
    if len(q) >= max_hits:
        wait = q[0] + window_s - now if q else window_s
        when = f"{int(wait // 3600) + 1} hours" if wait > 5400 else f"{int(wait // 60) + 1} minutes"
        raise HTTPException(status_code=429, detail=f"{done.format(n=max_hits)}, the most this free demo allows. You can {again} in about {when}.")
    q.append(now)


def limit_messages(session_id: str) -> None:
    check_limit(session_id, "messages", settings.MAX_MESSAGES_PER_HOUR, 3600, "You've asked {n} questions in the last hour", "ask again")


def limit_uploads(session_id: str) -> None:
    check_limit(session_id, "uploads", settings.MAX_UPLOADS_PER_DAY, 86400, "You've added {n} PDFs in the last day", "add more")


def reserve_parse_pages(pages: int) -> bool:
    # one statement, so two uploads at once can't both squeeze past the cap
    from app.db.database import SessionLocal
    with SessionLocal() as db:
        row = db.execute(text(
            "INSERT INTO parse_usage (day, pages) VALUES (CURRENT_DATE, :n) "
            "ON CONFLICT (day) DO UPDATE SET pages = parse_usage.pages + :n "
            "WHERE parse_usage.pages + :n <= :cap RETURNING pages"
        ), {"n": pages, "cap": settings.LLAMAPARSE_PAGES_PER_DAY}).first()
        db.commit()
        return row is not None
