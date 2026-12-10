# OpenRAG

Ask questions about your PDFs and get answers where every sentence links to the page it came from.

Live at [chat.crustgrowth.com](https://chat.crustgrowth.com), free and without an account. Built by [Dev Garg](https://github.com/devgxrg).

Not related to [Langflow's OpenRAG](https://github.com/langflow-ai/openrag), a separate project that happens to share the name.

I built OpenRAG to answer questions about a PDF from the PDF itself. Every sentence in an answer is tied to the page it came from, so you can check it, and when the documents don't hold the answer it says so instead of guessing. The language model only words the reply. Finding the passages, deciding whether they're relevant and placing the citations are all done by the system. Most of my time went into reading documents properly: I compared more than 20 OCR tools before settling on LlamaParse, and measured every change on a benchmark I froze before writing any of the pipeline. Parsing and the language model run in the cloud for now, because the free server can't run them. Search, embeddings and storage already run locally, and the cloud parts can be swapped for local models where privacy matters more than speed.

| | |
|---|---|
| Answer page found | 92% of questions, one chat per document |
| Answerable questions wrongly refused | 4.3% |
| My index of 9 OCR and retrieval scores | 26 → 59 against where the project started |

All three come from the frozen benchmark below, measured without the language model.

## How it works

```mermaid
flowchart LR
    A[PDF] --> B[LlamaParse<br/>page by page]
    B --> C[900-char chunks<br/>on line breaks]
    C --> D[granite-small<br/>embeddings]
    D --> E[(Weaviate)]
    Q[Question] --> F[Hybrid search<br/>BM25 + vectors]
    E --> F
    F --> G{Best match<br/>≥ 0.73?}
    G -- no --> H[Not found<br/>no LLM call]
    G -- yes --> I[LLM words<br/>the answer]
    I --> J[System places<br/>and checks citations]
    J --> K[Answer + pages]
```

### Reading the PDF

LlamaParse reads every page and returns it with its real page number. pdfplumber reads the tables too, and a table is added only when LlamaParse's text is missing 10% or more of its words, so tables aren't indexed twice but nothing LlamaParse drops is lost. If LlamaParse is down, PDFs with a real text layer are read with PyMuPDF. Scanned pages are refused instead, because a scan's own text layer is usually junk OCR. A page counts as a scan when one image covers half of it and it has under 20 visible characters.

### Chunks

900 characters with 150 overlap, cut at the last paragraph, line, sentence or word break, so table rows stay whole. Anything longer than the embedder's window is split again.

### Embeddings and search

IBM's granite-embedding-small-english-r2 on CPU. Weaviate runs keyword (BM25) and vector search together and merges them by rank. Keywords catch exact IDs, numbers and names that a small embedding model blurs. The app and the benchmark use the same search function, so what's measured is what runs.

### The relevance gate

If the best passage scores below 0.73 cosine, the answer is a fixed "I couldn't find anything about that in your documents" and the language model is never called. 0.73 is the 90th percentile score of 4,000 off-topic questions asked of 100 random web PDFs that aren't in the benchmark (SafeDocs). Nothing in it was tuned on the benchmark. Script: `backend/calibration/calibrate_cutoff.py`.

### Follow-ups

The message is searched on its own first. Only if nothing clears the gate is it searched again with the previous one, two, then three questions in front of it. Earlier answers are never used, and the language model never sees the chat history.

### The language model

Groq's free tier: gpt-oss-120b, then gpt-oss-20b, then qwen3.8-27b if the first is at its limit. It gets the passages and the question and writes plain text with no citations. If none of them answers, the reply is the top three passages quoted as they are.

### Citations

Placed by the system after the model has written the answer. Each sentence is embedded and cited to the closest passage that also contains every number in it. If no passage has those numbers, the sentence is marked "not in your documents". Tables and runs of short list items are cited as one block. Only the passages the answer cites are shown.

### The route

Next to each answer, a panel shows how it was found: how many passages were searched, the best match against the 0.73 bar, which earlier questions were used, and which model wrote it.

## How it's measured

Before building anything I froze a benchmark of 1,416 public PDFs with their own answer keys: DUDE (real questions over real documents), olmOCR-Bench (scans with human-checked tests) and OmniDocBench (755 pages with expert-annotated text and tables). `MANIFEST.json` holds a hash of every file, and `run.py` refuses to run if anything has changed. Changes are judged only on the tracks that don't use the language model, because its output isn't repeatable.

| Score, 0-100 | Start (v1) | Now |
|---|---|---|
| olmOCR overall | 36.1 | 49.7 |
| olmOCR tables | 15.6 | 69.8 |
| OmniDocBench text (100 minus edit distance) | 45.4 | 65.3 |
| OmniDocBench table structure (TEDS) | 0.0 | 48.1 |
| OmniDocBench formulas | 0.0 | 49.9 |
| DUDE page text, word F1 | 18.4 | 85.7 |
| 100 PDFs in one index: right document | 50.4 | 65.9 |
| 100 PDFs in one index: answer in the passages | 29.5 | 38.2 |
| 100 PDFs in one index: right page | 41.4 | 62.3 |
| My index: average of the nine | 26 | 59 |

One chat per document (original PDFs / image-only / exact text): right page 91.8 / 92.0 / 88.4%, answerable questions wrongly refused 4.3 / 5.8 / 6.9%.

The weak spot: of the questions a document can't answer, only 7-12% are refused. The gate measures whether a passage is on topic, not whether it holds the answer.

Rules I kept: settings come from principle and outside evidence, and the benchmark only confirms or rejects them. A change needs a gain clearly beyond noise and a reason that holds for documents in general. No sweeping many values and keeping the best one.

The benchmark code, the frozen question set and every run's summary are in `backend/benchmark/`. The datasets (3.2 GB) aren't; `fetch.py` downloads them again. The retrieval and refusal tracks can be rerun for free. The OCR tracks need about 5,400 LlamaParse credits to re-parse. Runs are tagged `95969d4`, a commit in the old repo.

## Decisions

Some of what I tried and dropped. The full log, with every number, is in [DECISIONS.md](DECISIONS.md).

- An answerability model. A SQuAD 2.0 model to decide whether any passage holds the answer took correct refusals from 7% to 86%, but also wrongly refused 57-67% of answerable questions. It was trained on Wikipedia paragraphs and rejects real questions about tables, boxes and layout. Removed.
- Rerankers as the relevance gate. Two cross-encoders against plain cosine, compared at the same level of noise let through: cosine wrongly refused fewer real questions at every level. No reranker.
- A reranker for ordering. A perfect reranker over the top 20 could add at most 9 points to the right-page rate, realistically 3-4. Skipped.
- Reading the text layer first on digital pages. Two designs modelled on Unstructured and pymupdf4llm scored within noise of LlamaParse for everything, and a text layer can be garbage that looks like normal characters. LlamaParse reads every page.
- Rewriting follow-up questions with the LLM. Built it, then took it out: it put the language model in the retrieval path.
- Embedding model. Four on my data: granite-small-r2 tied granite-r2 at three times the speed. Qwen3-0.6B retrieved best but managed 1.6 chunks a second on CPU.
- Chunk size. 600, 900, 1500 and 2500 characters showed no trend beyond noise, so 900 stayed.

## v1 to OpenRAG

v1 was a Gemini chatbot: 1500-word chunks embedded with all-MiniLM-L6-v2, which only reads the first 256 tokens of each, plain cosine top-12, and one prompt that did all the thinking. It kept its document collections in memory, so a restart lost them. When I first benchmarked the rebuilt starting point, every citation said page 1, because the parser returned no page numbers, and text cleaning was deleting table pipes and maths symbols.

OpenRAG keeps the idea and replaces almost everything else: real page numbers, whitespace-only text cleaning, line-aware chunks, a better embedder, hybrid search, a calibrated relevance gate, citations placed and checked by the system, and a language model that only words the answer.

## Known limits

- On-topic questions the documents can't answer still reach the language model, and only 7-12% of those are refused. The fix is a model that reads page layout, like LayoutLM or a DocVQA model.
- LlamaParse sometimes drops fields on digital pages.
- Short fragments like "and that?" score high against anything, so follow-ups work best as complete questions. The app says so under the input box.
- The citation number check can pass on numbers that happen to appear in junk text, and a sentence that mixes two passages is cited to one.
- Rate limits, upload progress and notices live in memory, so it runs as one server process.

## Running it locally

You need Docker, Python 3.10 and Node 22.

```bash
cd backend
cp .env.example .env              # add GROQ_API_KEY and LLAMA_CLOUD_API_KEY (both optional, both free)
docker compose up -d              # Postgres + Weaviate
python -m venv venv && venv/bin/pip install -r requirements.txt
venv/bin/alembic upgrade head
venv/bin/uvicorn app.main:app --reload

cd ../frontend
cp .env.example .env
npm install && npm run dev        # http://localhost:5173
```

Without a Groq key, answers are the passages themselves. Without a LlamaParse key, scanned PDFs are refused. The three sample PDFs ship already parsed, so they work either way.

Tests run against the real Postgres and Weaviate with the language model faked: `cd backend && venv/bin/pytest`.

## Deploying

One server, Docker, and a reverse proxy in front for the domain and HTTPS. The app container serves both the API and the built frontend on `127.0.0.1:8090`; Postgres and Weaviate aren't reachable from outside.

```bash
git clone https://github.com/devgxrg/OpenRAG && cd OpenRAG
cp .env.example .env              # set POSTGRES_PASSWORD, add the keys
docker compose up -d --build
```

An nginx site for the domain, if nginx is the reverse proxy:

```nginx
server {
    listen 80;
    server_name your.domain;
    client_max_body_size 50m;
    location / {
        proxy_pass http://127.0.0.1:8090;
        proxy_set_header Host $host;
        proxy_read_timeout 300s;
    }
}
```

Updating is `git pull && docker compose up -d --build`. It runs as one process on purpose (rate limits and upload progress are in memory), uses about 1 GB of RAM at rest, and deletes chats and their PDFs 7 days after their last message. `/api/v1/health` returns 503 when Postgres or Weaviate is down, for an uptime monitor.

## Layout

```
backend/
  app/modules/askai/services/
    document_service.py      reading PDFs, chunking, scan detection
    retrieval.py             the one search path
    rag_service.py           gate, follow-ups, answer
    attribution.py           citations
    llm.py                   Groq, wording only
  benchmark/                 the frozen benchmark
  calibration/               where 0.73 comes from
  samples/                   the three sample PDFs, pre-parsed
  tests/
frontend/src/                React 19, TypeScript, Tailwind v4
```

## Stack

FastAPI, PostgreSQL, Weaviate, sentence-transformers, LlamaParse, PyMuPDF, pdfplumber, Groq, React, Vite, Tailwind, Sentry.

## Credits

Benchmark data: [DUDE](https://github.com/jordyvl/DUDE_loader) (CC BY 4.0), [olmOCR-Bench](https://huggingface.co/datasets/allenai/olmOCR-bench) (ODC-BY), [OmniDocBench](https://github.com/opendatalab/OmniDocBench) (Apache-2.0, for research). Scorers copied from [DUDEeval](https://github.com/Jordy-VL/DUDEeval) (MIT) and [olmocr](https://github.com/allenai/olmocr) (Apache-2.0). Calibration PDFs: [SafeDocs](https://digitalcorpora.org/corpora/file-corpora/cc-main-2021-31-pdf-untruncated/) from Digital Corpora.

Sample PDFs: [RAPTOR](https://arxiv.org/abs/2401.18059) (Sarthi et al., ICLR 2024, CC BY 4.0), [NIST SP 1300](https://doi.org/10.6028/NIST.SP.1300) (US government work), and [US patent 821,393](https://patents.google.com/patent/US821393A) by Orville and Wilbur Wright (1906, public domain).

## License

MIT
