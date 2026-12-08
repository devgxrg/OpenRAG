import asyncio
import os
import warnings
from pathlib import Path
from contextlib import asynccontextmanager

import sentry_sdk
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.v1.router import api_v1_router
from app.config import SENTRY_PRIVACY, settings
from app.core import errors

os.environ["TOKENIZERS_PARALLELISM"] = "false"
warnings.filterwarnings("ignore")

if settings.SENTRY_DSN:
    sentry_sdk.init(dsn=settings.SENTRY_DSN, environment=settings.APP_ENV, data_collection=SENTRY_PRIVACY)


async def _purge_forever():
    from app.db.database import SessionLocal
    from app.modules.askai.services import chat_service

    def once():
        with SessionLocal() as db:
            return chat_service.delete_expired(db)
    while True:
        try:
            await asyncio.to_thread(once)
        except Exception:
            sentry_sdk.capture_exception()
        await asyncio.sleep(6 * 3600)


@asynccontextmanager
async def lifespan(app: FastAPI):
    from app.core.services import get_pdf_processor, get_vector_store
    get_vector_store(), get_pdf_processor()  # load models before the first request, not during it
    from app.modules.askai.services import sample_seed
    sample_seed.load()
    purge = asyncio.create_task(_purge_forever())
    yield
    purge.cancel()
    from app.core.services import close_weaviate_client
    close_weaviate_client()


def create_app() -> FastAPI:
    public = settings.APP_ENV == "production"
    app = FastAPI(title="OpenRAG", lifespan=lifespan, **({"docs_url": None, "redoc_url": None, "openapi_url": None} if public else {}))
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.FRONTEND_ORIGINS,
        allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(api_v1_router, prefix="/api/v1")
    errors.install(app)
    static = Path(__file__).resolve().parent.parent / "static"  # the built frontend, only in the Docker image
    if static.is_dir():
        app.mount("/", StaticFiles(directory=static, html=True), name="frontend")
    return app


app = create_app()
