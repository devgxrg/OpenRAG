# needs Postgres + Weaviate running (docker compose up -d); the LLM is faked
import os
import uuid

# before `app` is imported: own database, no real keys
os.environ["POSTGRES_DB"] = "ragchat_test"
os.environ["SENTRY_DSN"] = ""  # tests raise errors on purpose
os.environ["LLAMA_CLOUD_API_KEY"] = ""

import fitz
import psycopg2
import pytest
from fastapi.testclient import TestClient


def _create_test_db():
    conn = psycopg2.connect(host="localhost", user="postgres", password="postgres", dbname="postgres")
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_database WHERE datname='ragchat_test'")
        if not cur.fetchone():
            cur.execute("CREATE DATABASE ragchat_test")
    conn.close()


_create_test_db()

from app.db.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.modules.askai.db import models  # noqa: E402,F401
from app.modules.askai.services import llm as llm_service  # noqa: E402

Base.metadata.create_all(bind=engine)
PREFIX = "/api/v1/askai"


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def sid():
    return str(uuid.uuid4())


@pytest.fixture
def h(sid):
    return {"X-Session-Id": sid}


@pytest.fixture
def llm(monkeypatch):
    calls = []

    def fake(messages):
        # restates the start of each passage, so the system has something to cite
        if "Passages:" not in messages[-1]["content"]:  # the chat-title call
            return "Mock title", "mock-model"
        calls.append(messages)
        blocks = messages[-1]["content"].split("Passages:\n", 1)[1].split("\n\nQuestion:")[0].split("\n\nFrom ")
        return " ".join(" ".join(b.split(":\n", 1)[-1].split()[:12]).rstrip(".") + "." for b in blocks), "mock-model"

    monkeypatch.setattr(llm_service, "phrase", fake)
    return calls


@pytest.fixture
def new_chat(client, h):
    created = []

    def make(headers=None):
        r = client.post(f"{PREFIX}/chats", headers=headers or h)
        assert r.status_code == 201
        created.append((r.json()["id"], headers or h))
        return r.json()["id"]

    yield make
    for chat_id, headers in created:
        client.delete(f"{PREFIX}/chats/{chat_id}", headers=headers)


def make_pdf(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_textbox(fitz.Rect(50, 50, 550, 780), text, fontsize=11)
    data = doc.tobytes()
    doc.close()
    return data


def upload(client, headers, chat_id, name, data):
    return client.post(f"{PREFIX}/chats/{chat_id}/upload-pdf", headers=headers, files={"pdf": (name, data, "application/pdf")})
