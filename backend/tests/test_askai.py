import uuid
from datetime import datetime, timedelta

from sqlalchemy import text

from app.config import settings
from app.core import limits, services
from app.db.database import SessionLocal
from app.db.vector_store import collection_name
from app.modules.askai.db.models import Message
from app.modules.askai.services import llm, rag_service
from app.modules.askai.services.document_service import Refused
from app.modules.askai.services import llm as llm_module
from tests.conftest import PREFIX, make_pdf, upload

ALPHA = make_pdf("The alpha protocol requires a bid security of 2 percent of the estimated project cost. " * 6)
BETA = make_pdf("The beta schedule states the completion period is eighteen months from the date of award. " * 6)


def ask(client, h, chat_id, q="What does the document say?"):
    r = client.post(f"{PREFIX}/chats/{chat_id}/messages", headers=h, json={"message": q})
    assert r.status_code == 200, r.text
    return r.json()


def vector_count(chat_id):
    col = services.get_vector_store().client.collections.get(collection_name(chat_id))
    return col.aggregate.over_all(total_count=True).total_count


def test_llm_gets_only_passages_and_question_no_history(client, h, new_chat, llm):
    chat_id = new_chat()
    upload(client, h, chat_id, "alpha.pdf", ALPHA)
    ask(client, h, chat_id, "What is the bid security?")
    ask(client, h, chat_id, "What is the bid security in the alpha protocol?")
    assert [m["role"] for m in llm[1]] == ["system", "user"]
    assert "Passages:" in llm[1][1]["content"] and "Follow-up to" not in llm[1][1]["content"]

def test_upload_answer_has_page_sources(client, h, new_chat, llm):
    chat_id = new_chat()
    assert upload(client, h, chat_id, "alpha.pdf", ALPHA).status_code == 202
    body = ask(client, h, chat_id, "What is the bid security?")
    assert body["sources"] and all(s["source"] == "alpha.pdf" for s in body["sources"])
    assert body["sources"][0]["location"].startswith("Page 1")
    assert "From alpha.pdf, Page 1" in llm[0][-1]["content"]


def test_remove_one_doc_drops_only_its_sources(client, h, new_chat, llm):
    chat_id = new_chat()
    upload(client, h, chat_id, "alpha.pdf", ALPHA)
    upload(client, h, chat_id, "beta.pdf", BETA)
    assert "alpha.pdf" in {s["source"] for s in ask(client, h, chat_id, "What is the bid security?")["sources"]}

    assert client.delete(f"{PREFIX}/chats/{chat_id}/pdfs/alpha.pdf", headers=h).status_code == 200
    assert all(s["source"] == "beta.pdf" for s in ask(client, h, chat_id, "What is the bid security?")["sources"])
    after = ask(client, h, chat_id, "What is the completion period?")["sources"]
    assert after and {s["source"] for s in after} == {"beta.pdf"}


def test_same_file_twice_does_not_double_vectors(client, h, new_chat, llm):
    chat_id = new_chat()
    upload(client, h, chat_id, "alpha.pdf", ALPHA)
    n = vector_count(chat_id)
    assert n > 0
    upload(client, h, chat_id, "alpha-copy.pdf", ALPHA)
    assert vector_count(chat_id) == n


def test_sessions_are_isolated(client, h, new_chat, llm):
    chat_id = new_chat()
    other = {"X-Session-Id": str(uuid.uuid4())}
    assert client.get(f"{PREFIX}/chats", headers=other).json() == []
    assert client.get(f"{PREFIX}/chats/{chat_id}", headers=other).status_code == 404
    assert client.post(f"{PREFIX}/chats/{chat_id}/messages", headers=other, json={"message": "hi"}).status_code == 404
    assert client.delete(f"{PREFIX}/chats/{chat_id}", headers=other).status_code == 404
    assert upload(client, other, chat_id, "alpha.pdf", ALPHA).status_code == 404


def test_missing_or_bad_session_header(client):
    assert client.get(f"{PREFIX}/chats").status_code == 422
    assert client.get(f"{PREFIX}/chats", headers={"X-Session-Id": "nope"}).status_code == 400


def test_message_rate_limit(client, h, new_chat, llm, monkeypatch):
    chat_id = new_chat()
    limits._hits.clear()
    monkeypatch.setattr(settings, "MAX_MESSAGES_PER_HOUR", 2)
    ask(client, h, chat_id)
    ask(client, h, chat_id)
    r = client.post(f"{PREFIX}/chats/{chat_id}/messages", headers=h, json={"message": "third"})
    assert r.status_code == 429


def test_no_llm_answer_falls_back_to_cited_passages(client, h, new_chat, monkeypatch):
    monkeypatch.setattr(llm, "phrase", lambda messages: None)
    chat_id = new_chat()
    upload(client, h, chat_id, "alpha.pdf", ALPHA)
    body = ask(client, h, chat_id, "What is the bid security?")
    assert body["reply"].startswith(rag_service.FALLBACK_INTRO)
    assert "**[1] alpha.pdf, Page 1**" in body["reply"] and "2 percent" in body["reply"]
    assert client.get(f"{PREFIX}/chats", headers=h).json()[0]["title"] == "What is the bid security?"


def test_nothing_relevant_means_fixed_reply_and_no_llm_call(client, h, new_chat, llm):
    chat_id = new_chat()
    assert ask(client, h, chat_id, "hello")["reply"] == rag_service.NO_DOCS_REPLY
    upload(client, h, chat_id, "alpha.pdf", ALPHA)
    body = ask(client, h, chat_id, "Who painted the Mona Lisa?")
    assert body["reply"] == rag_service.NOT_FOUND_REPLY and body["sources"] == []
    assert llm == []


def test_llamaparse_pages_keep_numbers_and_tables(monkeypatch):
    proc = services.get_pdf_processor()
    tables = [{"content": "Table 1 on page 3:\nHeaders: Item | Cost\nBid security | 2%", "page": 3},
              {"content": "Table 2 on page 3:\nHeaders: Contact | Email\nAcme Ltd | sales@acme.test", "page": 3}]
    monkeypatch.setattr(proc, "extract_tables", lambda path: tables)
    md = "| Item | Cost |\n|---|---|\n| Bid security | 2% |\n\nα ≤ β — “quoted”"

    class FakeParser:
        def get_json_result(self, path):
            return [{"pages": [{"page": 1, "md": "Cover"}, {"page": 2, "md": ""}, {"page": 3, "md": md}]}]

    real, proc.llama_parser, proc.has_llamaparse = getattr(proc, "llama_parser", None), FakeParser(), True
    try:
        engine, pages, kept = proc.extract("x.pdf")
    finally:
        proc.llama_parser = real
        proc.has_llamaparse = real is not None
    assert (engine, pages, kept) == ("llamaparse", {1: "Cover", 3: md}, tables[1:])


def test_daily_llamaparse_allowance(monkeypatch):
    with SessionLocal() as db:
        db.execute(text("DELETE FROM parse_usage"))
        db.commit()
    monkeypatch.setattr(settings, "LLAMAPARSE_PAGES_PER_DAY", 50)
    assert limits.reserve_parse_pages(30)
    assert not limits.reserve_parse_pages(30)  # refused, and not counted
    assert limits.reserve_parse_pages(20)


def test_status_notices_tell_visitors_what_is_degraded(client, monkeypatch):
    from app.core import status
    monkeypatch.setattr(settings, "GROQ_API_KEY", "k")
    monkeypatch.setattr(settings, "LLAMA_CLOUD_API_KEY", "k")
    monkeypatch.setattr(settings, "LLAMAPARSE_PAGES_PER_DAY", 40)
    monkeypatch.setattr(status, "_notices", {})
    with SessionLocal() as db:
        db.execute(text("DELETE FROM parse_usage"))
        db.commit()
    get = lambda: client.get(f"{PREFIX}/status").json()["notices"]
    assert get() == []
    limits.reserve_parse_pages(25)
    assert "nearly used up (15 pages left)" in get()[0]
    status.set_notice("llm", status.LLM_BACKUP)
    assert status.LLM_BACKUP in get()
    status.set_notice("llm", None)
    assert status.LLM_BACKUP not in get()


def test_scans_are_refused_with_the_reason_when_llamaparse_is_skipped():
    proc = services.get_pdf_processor()
    reason = "Today's scan-reading allowance is used up."
    try:
        proc.extract("samples/wright-brothers-flying-machine-patent.pdf", reason)
        assert False, "a scan must not be indexed from its own text layer"
    except Refused as e:
        assert str(e) == f"This PDF has scanned pages. {reason}"
    engine, pages, _ = proc.extract("samples/nist-csf-2-small-business-guide.pdf", reason)
    assert engine == "pymupdf" and pages


def test_split_text_bounds_overlap_and_lines():
    split = services.get_pdf_processor().split_text
    text = "\n".join(f"| row {i} | value {i * 7} |" for i in range(200))
    chunks = split(text, 900, 150)
    assert all(len(c) <= 900 for c in chunks) and len(chunks) > 1
    assert all(c.startswith("|") and c.endswith("|") for c in chunks)
    assert all(a.splitlines()[-1] in b for a, b in zip(chunks, chunks[1:]))
    assert "".join(chunks).count("row 199 ") == 1 and split("short", 900, 150) == ["short"]


def test_failed_vector_write_fails_the_upload_and_leaves_nothing(client, h, new_chat, monkeypatch):
    vs = services.get_vector_store()

    def boom(*a, **k):
        raise RuntimeError("embedder out of memory")

    chat_id = new_chat()
    monkeypatch.setattr(vs.embedding_model, "encode", boom)
    r = upload(client, h, chat_id, "alpha.pdf", ALPHA)
    job = client.get(f"{PREFIX}/upload-status/{r.json()['job_id']}", headers=h).json()
    assert job["status"] == "failed" and "out of memory" not in job["error"]
    assert job["error"].startswith("Something failed on the server while ") and "reported" in job["error"]
    monkeypatch.undo()
    assert client.get(f"{PREFIX}/chats/{chat_id}/docs", headers=h).json()["pdfs"] == []
    assert vector_count(chat_id) == 0


def test_upload_refuses_long_or_unreadable_pdfs(client, h, new_chat, monkeypatch):
    chat_id = new_chat()
    limits._hits.clear()
    monkeypatch.setattr(settings, "MAX_PDF_PAGES", 1)
    import fitz
    doc = fitz.open(); doc.new_page(); doc.new_page(); two = doc.tobytes(); doc.close()
    r = upload(client, h, chat_id, "long.pdf", two)
    assert r.status_code == 400 and r.json()["detail"].startswith("This PDF has 2 pages; this free demo takes up to 1.")
    assert upload(client, h, chat_id, "junk.pdf", b"not a pdf").status_code == 400
    assert upload(client, h, chat_id, "alpha.pdf", ALPHA).status_code == 202


def test_follow_up_adds_previous_questions_only_when_alone_finds_nothing(monkeypatch):
    found = {"What is the completion period? and that?": ["beta hit"], "What is the bid security?": ["alpha hit"]}
    searched = []
    monkeypatch.setattr(rag_service, "find_passages", lambda chat, q: searched.append(q) or found.get(q, []))
    earlier = [Message(sender="user", text="What is the completion period?"), Message(sender="bot", text="Eighteen months [1].")]
    assert rag_service.search_with_follow_up("c", earlier, "and that?") == (["beta hit"], ["What is the completion period?"])
    assert searched == ["and that?", "What is the completion period? and that?"]
    assert rag_service.search_with_follow_up("c", earlier, "What is the bid security?") == (["alpha hit"], [])
    assert rag_service.search_with_follow_up("c", earlier, "noice") == ([], [])


def test_llm_sees_earlier_questions_only_on_a_follow_up_never_answers(client, h, new_chat, llm, monkeypatch):
    chat_id = new_chat()
    upload(client, h, chat_id, "beta.pdf", BETA)
    ask(client, h, chat_id, "What is the completion period of the beta schedule?")
    real = rag_service.find_passages
    monkeypatch.setattr(rag_service, "find_passages", lambda chat, q: [] if q == "and that?" else real(chat, q))
    r = ask(client, h, chat_id, "and that?")
    prompt = llm[-1][1]["content"]
    assert r["sources"] and [m["role"] for m in llm[-1]] == ["system", "user"]
    assert "Follow-up to: What is the completion period of the beta schedule?\nQuestion: and that?" in prompt
    assert "mock answer" not in prompt


def test_chat_question_limit(client, h, new_chat, llm, monkeypatch):
    chat_id = new_chat()
    limits._hits.clear()
    monkeypatch.setattr(settings, "MAX_QUESTIONS_PER_CHAT", 1)
    ask(client, h, chat_id)
    r = client.post(f"{PREFIX}/chats/{chat_id}/messages", headers=h, json={"message": "again"})
    assert r.status_code == 429 and "1-question limit" in r.json()["detail"]


def test_system_places_citations_and_flags_unsupported_numbers(client, h, new_chat, monkeypatch):
    # the LLM cites the wrong passage and makes up a figure
    monkeypatch.setattr(llm, "phrase", lambda messages: ("The bid security is 2 percent of the cost [7]. It must be paid within 45 days.", "m"))
    chat_id = new_chat()
    upload(client, h, chat_id, "alpha.pdf", ALPHA)
    body = ask(client, h, chat_id, "What is the bid security?")
    assert body["reply"] == "The bid security is 2 percent of the cost [1]. It must be paid within 45 days [?]."
    assert body["route"]["found"] and body["route"]["unsupported"] == 1 and body["route"]["model"] == "m"
    assert [x["id"] for x in body["sources"]] == [1]
    bot = client.get(f"{PREFIX}/chats/{chat_id}", headers=h).json()[-1]
    assert bot["sources"][0]["page"] == "1" and bot["route"]["gate"] == settings.RELEVANCE_MIN_SIMILARITY


def test_samples_are_listed_and_added_like_uploads(client, h, new_chat, llm):
    samples = client.get(f"{PREFIX}/samples").json()
    assert {s["id"] for s in samples} == {"raptor", "nist-csf", "wright"} and all(s["questions"] and s["credit"] for s in samples)
    chat_id = new_chat()
    limits._hits.clear()
    assert client.post(f"{PREFIX}/chats/{chat_id}/samples/nist-csf", headers=h).status_code == 202
    assert client.get(f"{PREFIX}/chats/{chat_id}/docs", headers=h).json()["pdfs"][0]["name"] == "nist-csf-2-small-business-guide.pdf"
    assert client.post(f"{PREFIX}/chats/{chat_id}/samples/nist-csf", headers=h).status_code == 400
    assert client.post(f"{PREFIX}/chats/{chat_id}/samples/nope", headers=h).status_code == 404



def test_chat_is_named_by_first_message_then_renamed_in_background(client, h, new_chat, llm, monkeypatch):
    chat_id = new_chat()
    upload(client, h, chat_id, "alpha.pdf", ALPHA)
    ask(client, h, chat_id, "What is the bid security?")  # TestClient runs background tasks before returning
    assert {c["id"]: c["title"] for c in client.get(f"{PREFIX}/chats", headers=h).json()}[chat_id] == "Mock title"
    monkeypatch.setattr(llm_module, "phrase", lambda messages: None)
    other = new_chat()
    ask(client, h, other, "What is the bid security?")
    assert {c["id"]: c["title"] for c in client.get(f"{PREFIX}/chats", headers=h).json()}[other] == "What is the bid security?"


def test_background_title_is_skipped_when_the_chat_was_deleted_meanwhile(client, h, new_chat, monkeypatch):
    chat_id = new_chat()
    upload(client, h, chat_id, "alpha.pdf", ALPHA)
    monkeypatch.setattr(llm_module, "phrase", lambda messages: None)
    ask(client, h, chat_id, "What is the bid security?")

    def delete_then_title(messages):
        assert client.delete(f"{PREFIX}/chats/{chat_id}", headers=h).status_code in (200, 204)
        return "Late title", "mock-model"
    monkeypatch.setattr(llm_module, "phrase", delete_then_title)
    rag_service.better_title(uuid.UUID(chat_id), h["X-Session-Id"], "What is the bid security?")


def test_samples_are_seeded_pre_parsed():
    from app.modules.askai.services import sample_seed
    from app.modules.askai.db.models import Document
    from app.utils import get_file_hash
    sample_seed.load()
    assert sample_seed.load() == 0
    with SessionLocal() as db:
        for f in sample_seed._sample_files():
            doc = db.query(Document).filter(Document.file_hash == get_file_hash(str(sample_seed.SAMPLES_DIR / f))).first()
            assert doc and doc.chunks


def test_limits_and_missing_things_are_explained(client, h, monkeypatch):
    monkeypatch.setattr(settings, "MAX_MESSAGES_PER_HOUR", 0)
    r = client.post(f"{PREFIX}/chats/{uuid.uuid4()}/messages", headers=h, json={"message": "hi"})
    assert r.status_code == 429 and r.json()["detail"].startswith("You've asked 0 questions in the last hour, the most this free demo allows. You can ask again in about")
    r = client.get(f"{PREFIX}/chats/{uuid.uuid4()}", headers=h)
    assert r.status_code == 404 and r.json()["detail"].startswith("This chat no longer exists.")
    r = client.post(f"{PREFIX}/chats/{uuid.uuid4()}/messages", headers=h, json={})
    assert r.status_code == 422 and "message" in r.json()["detail"]


def test_short_list_items_are_cited_as_one_block():
    from app.modules.askai.services import attribution
    src = [{"id": 1, "full_content": "The CSF Core has six functions: Govern, Identify, Protect, Detect, Respond and Recover."},
           {"id": 2, "full_content": "Training took 3.5 days on 8 GPUs."}]
    text, bad = attribution.attribute("The six functions are:\n- **Govern**\n- Identify\n- Protect\n- Detect\n- Respond\n- Recover", src)
    assert text.splitlines()[-1] == "[1]" and bad == 0, text


def test_chats_and_their_pdfs_are_deleted_after_a_week(client, h, new_chat):
    from app.modules.askai.db.models import Chat, Document
    from app.modules.askai.services import chat_service
    old, fresh = new_chat(), new_chat()
    upload(client, h, old, "alpha.pdf", ALPHA)
    assert client.post(f"{PREFIX}/chats/{old}/samples/nist-csf", headers=h).status_code == 202
    upload(client, h, fresh, "beta.pdf", BETA)
    with SessionLocal() as db:
        db.get(Chat, uuid.UUID(old)).updated_at = datetime.now() - timedelta(days=8)
        db.commit()
        assert chat_service.delete_expired(db) >= 1  # the test database can hold older leftovers too
        names = {d.filename for d in db.query(Document).all()}
    assert client.get(f"{PREFIX}/chats/{old}", headers=h).status_code == 404
    assert not services.get_weaviate_client().collections.exists(collection_name(old))
    assert "alpha.pdf" not in names and "beta.pdf" in names
    assert "nist-csf-2-small-business-guide.pdf" in names  # samples are never deleted
