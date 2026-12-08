# Notices live in memory: a failed call sets one, the next good call clears it. One process only.
import sentry_sdk
from sqlalchemy import text

from app.config import settings

_notices: dict[str, str] = {}

LLM_BACKUP = ("The main language model has reached its free limit, so answers are worded by a smaller backup model "
              "and may read less well. Sources and citations are unaffected.")
LLM_DOWN = ("The language model has reached its free limit or isn't responding, so answers show the matching passages "
            "themselves instead of a written answer.")
SCAN_CREDITS = ("The scan reader's credits are used up. Scanned PDFs can't be added, and other PDFs are read with a "
                "simpler reader that handles tables less well.")
SCAN_DOWN = ("The scan reader isn't responding. Scanned PDFs can't be added right now, and other PDFs are read with a "
             "simpler reader that handles tables less well.")


def set_notice(key: str, message: str | None) -> None:
    if message:
        if _notices.get(key) != message:
            sentry_sdk.capture_message(message, level="warning")  # only when it changes, or I get one alert per request
        _notices[key] = message
    else:
        _notices.pop(key, None)


def scan_allowance_left() -> int:
    from app.db.database import SessionLocal
    with SessionLocal() as db:
        used = db.execute(text("SELECT pages FROM parse_usage WHERE day = CURRENT_DATE")).scalar() or 0
    return settings.LLAMAPARSE_PAGES_PER_DAY - used


def notices() -> list[str]:
    out = list(_notices.values())
    if not settings.GROQ_API_KEY:
        out.append(LLM_DOWN)
    if not settings.LLAMA_CLOUD_API_KEY:
        out.append(SCAN_DOWN)
    elif "scan" not in _notices:
        left = scan_allowance_left()
        if left < settings.MAX_PDF_PAGES:
            out.append(
                "Today's scan-reading allowance is used up. Scanned PDFs can't be added until tomorrow, and other PDFs "
                "are read with a simpler reader that handles tables less well." if left <= 0 else
                f"Today's scan-reading allowance is nearly used up ({left} pages left). Longer PDFs are read with a "
                "simpler reader that handles tables less well, and longer scanned PDFs can't be added until tomorrow."
            )
    return out
