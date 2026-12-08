# Every failure reaches the visitor as the actual problem in plain words. Never a raw exception.
import sentry_sdk
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

UNEXPECTED = "The server hit an unexpected error. This has been reported; try again in a moment."
CHAT_GONE = "This chat no longer exists. It may have been deleted in another tab; reload the page."

STAGE_WORDS = {
    "llama_loading": "reading the pages", "pymupdf_loading": "reading the pages",
    "extracting_content": "reading the pages", "extracting_tables": "reading the tables",
    "creating_chunks": "splitting the text", "adding_to_vector_store": "adding it to the search index",
    "saving_metadata": "saving it",
}


def explain(e: Exception) -> str:
    kind = f"{type(e).__module__}.{type(e).__name__}".lower()
    if "weaviate" in kind:
        return "The search index isn't responding, so documents can't be searched or added right now. This has been reported; try again in a few minutes."
    if "sqlalchemy" in kind or "psycopg" in kind:
        return "The chat database isn't responding, so chats can't be loaded or saved right now. This has been reported; try again in a few minutes."
    return UNEXPECTED


def install(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError):
        fields = ", ".join(str(err["loc"][-1]) for err in exc.errors())
        return JSONResponse(status_code=422, content={"detail": f"The request was missing or had an invalid value for: {fields}. Reload the page and try again."})

    @app.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception):
        sentry_sdk.capture_exception(exc)
        return JSONResponse(status_code=500, content={"detail": explain(exc)})
