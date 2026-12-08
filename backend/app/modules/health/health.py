from datetime import datetime

from fastapi import APIRouter, Response
from sqlalchemy import text

from app.config import settings
from app.db.database import engine
from app.modules.health.models.health import HealthResponse

router = APIRouter()


def _check(fn) -> str:
    try:
        fn()
        return "ok"
    except Exception as e:
        return f"error: {e.__class__.__name__}"


@router.get("/health", response_model=HealthResponse, tags=["Health"])
def health_check(response: Response):
    def db():
        with engine.connect() as c:
            c.execute(text("SELECT 1"))

    def weaviate():
        from app.core.services import get_weaviate_client
        assert get_weaviate_client().is_ready()

    database, wv = _check(db), _check(weaviate)
    if database != "ok" or wv != "ok":
        response.status_code = 503  # UptimeRobot only looks at the status code
    return {
        "status": "healthy" if database == "ok" and wv == "ok" else "degraded",
        "timestamp": datetime.now().isoformat(),
        "llamaparse": "available" if settings.LLAMA_CLOUD_API_KEY else "unavailable (PyMuPDF only: scanned PDFs can't be read)",
        "database": database,
        "weaviate": wv,
    }
