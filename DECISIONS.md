# Decisions

Everything I tried while rebuilding my old PDF chatbot into OpenRAG, from 24 Nov to 8 Dec 2026: what broke, what I tested, the numbers, and why I kept one option over another.

Numbers are as measured at the time. "Pooled" means 100 DUDE documents in one index (220 questions). "Single-doc" or "original" means one chat per document on the original PDFs (390 questions, track `dude_qa_original`). Every run named here is in `backend/benchmark/results/`.

## Rules I set at the start

- The system decides, the LLM only words the answer. It doesn't pick passages, judge relevance, place citations, handle follow-ups or decide whether something was answered. It never sees chat history or earlier answers.
- No paid LLM.
- Don't overfit to the benchmark. Settings come from principle and outside evidence; the benchmark only confirms or rejects them. A change needs a gain clearly beyond noise and a reason that holds for documents in general. No best-of-many sweeps. When results are close, the standard choice wins. Calibration data comes from outside the benchmark.
- Changes are judged on the benchmark tracks that don't involve the LLM. LLM output isn't repeatable, models get retired and free limits break runs, so it isn't benchmarked.
- The benchmark is frozen. Nothing listed in `MANIFEST.json` gets edited; only `adapter.py` changes with the app.
- No handwriting in the OCR tests. Nobody will use this on handwritten documents.
- Big documents are out of scope. This is a demo.
- Fix things as a system, not with patches for one case.

## Timeline

| Date | Work |
|---|---|
| 24 Nov | Compared v1 with my later V2 backend, rebuilt v1 on V2's FastAPI layout, fixed V2's bugs, hit Gemini 503s, audited what the LLM was doing, designed and froze the benchmark |
| 25 Nov | No-LLM baseline, LlamaParse credit accounting, a manual cache key, raw LlamaParse responses saved for free |
| 26 Nov | Fixed text cleaning and page numbers, new chunking, hybrid search, new answer layer (Groq, strict prompt, relevance cutoff, extractive fallback), removed Tesseract and Gemini |
| 27 Nov | Repo cleanup, embedding model research and a 4-model run, table chunking and silent data loss, chunk size retest |
| 30 Nov | Page cap, duplicate tables, reranker headroom, cutoff from outside PDFs, stale hash reuse, follow-ups, question cap, cross-encoder gate |
| 1 Dec | Follow-ups without the LLM, score summary, text-layer-first parsing tested |
| 7 Dec | Text-layer-first removed, new repo, frontend, system-placed citations, samples, LlamaParse event-loop bug, scan guard, model-load race, QA answerability model tried and removed |
| 8 Dec | Chat titles, daily scan allowance, notices, error alerts, plain error messages, pre-parsed samples, list citations, benchmark made public, code cleanup |

## 24 Nov: v1 against V2

I wanted to know if V2, a later backend of mine, was actually better at RAG or only better structured.

The RAG core was the same in both: all-MiniLM-L6-v2, word-window chunks (v1 1500/200 words, V2 1000/200), pdfplumber tables, dense cosine top-k (12 and 15), no BM25, no reranking, no query rewriting, one Gemini prompt.

V2 was better on plumbing. It survived restarts (v1 kept collections in a dict, so a restart silently dropped every document). It took more file types, parsed with LlamaParse, then PyMuPDF, then Tesseract, numbered its citations and retried Gemini.

V2 was worse in places. Its prompt allowed outside knowledge. It sent chat history newest first. Removing a document crashed (`vector_store` undefined) and never deleted its chunks. Tables were probably indexed twice (LlamaParse markdown plus pdfplumber). Neither handled follow-ups. V2's LangChain path wasn't even live (`USE_LANGCHAIN_RAG=false`).

Decision: rebuild v1 on V2's structure.

## 24 Nov: the rebuild

Free to run, PDF only, V2's logic ported with its bugs fixed, v1's UI adapted to the new API. I built the FastAPI app in V2's layout with Alembic, docker-compose (Postgres and Weaviate) and pinned requirements.

Bugs fixed: history now goes oldest first; removing a document deletes its Weaviate chunks and doesn't crash; the same file twice doesn't double its vectors; the chat title step no longer breaks when the LLM fails. A failed LLM call returns an error and saves nothing (V2 stored the error text as the bot's reply).

Eight integration tests run against real Postgres and Weaviate with the LLM faked. To check they could fail, I put three of V2's bugs back one at a time (no vector delete, newest-first history, double insert). Each broke its test.

## 24 Nov: public demo basics

No accounts. Each browser gets a random UUID in localStorage, sent as `X-Session-Id`, and every query is scoped to it. Rate limits in memory: 60 messages an hour and 10 uploads a day per session. In-memory counters only work for one process; that's noted in the code.

## 24 Nov: endless "thinking"

The frontend couldn't create a chat. A bulk replace had turned `fetch` into `api(` inside the `api()` helper itself, so it recursed forever. I guessed CORS twice before reading the browser console. Lesson: a build only checks syntax, run it in a browser. The long "thinking" spinner was Gemini retrying 503s for about 16 seconds, not a hang.

## 24-25 Nov: which LLM, and what it's for

Gemini was returning 503 "high demand" and its free tier is reportedly about 20 requests a day, so the 750 calls a benchmark run needs were impossible. I looked at Gemini's paid tier, Groq's free tier, OpenRouter (50 free requests a day), Cerebras (trial only), Mistral and self-hosting on a CPU server.

Before picking one I audited what the LLM was doing, and it was doing all the thinking: picking from about 15,000 words of context, synthesising, answering from outside knowledge when the documents had nothing, handling follow-ups from the last 10 messages, writing titles. So the plan became: better retrieval (BM25, vectors, rank fusion), smaller evidence units, a "not found" decided without the LLM, and the LLM made optional, for wording only, with a fallback that quotes the passages.

Decision: Groq's free tier, gpt-oss-120b, then gpt-oss-20b, then qwen3.8-27b. Each has its own quota (30 requests a minute, 1K a day, 8K tokens a minute, 200K tokens a day). If all three fail, the answer is the passages themselves.

## 24 Nov: what I took from an earlier project

From a legal-search project of mine I took the settings, not the data: hybrid vector plus BM25 with reciprocal rank fusion, ~900-character chunks with 150 overlap, an abstention cutoff (recalibrated here), a strict passages-only prompt, separate search and answer steps, the Groq cascade, and the idea of a frozen baseline. I didn't take its FAISS store, its anonymiser or its model-comparison screens.

It also showed a bug: all-MiniLM-L6-v2 only embeds the first 256 tokens, so 1000-word chunks (about 1,200 tokens) had about 21% of their text represented.

I briefly started building an evaluation set from that project's legal judgments, then deleted it. A general document system tuned on legal data is tuned to legal data.

## 24 Nov: the frozen benchmark

I wanted it hard and strict: mostly scanned documents, real ground truth for OCR as well as answers, frozen before building anything, never edited after.

Ground truth needed thought. DUDE's answers are real, but its retrieval labels are partial (60 of 411 had answer pages in the sample) and its shipped OCR is Azure output, not truth. If the OCR is wrong you can't judge the answers, so there are three layers, each with its own ground truth:

1. OCR on real scans against human-checked tests (olmOCR-Bench).
2. OCR against exact text: born-digital DUDE pages rasterised, with the original text layer as truth.
3. Answering run twice, once on the true text and once on the image-only copy. The gap is what OCR costs.

Datasets, pinned to commits: DUDE (`jordyvl/DUDE_loader` @ b3662175), olmOCR-Bench (`allenai/olmOCR-bench` @ 54a96a6f: old scans, tables, multi-column, long tiny text; maths and headers/footers skipped), OmniDocBench (`opendatalab/OmniDocBench` @ aa1ee96d, all 755 English pages), and DUDE's official labels from Zenodo 7680617, MD5 checked.

Things I got wrong and fixed before freezing:

- olmOCR's "old scans" are mostly handwriting (57 of 98 are cursive letters). I labelled all 98 by eye and kept the 33 typed ones (185 checks).
- olmOCR's "absent" checks test output style (headers, page numbers), not reading, so I dropped them.
- Table checks need markdown or HTML tables in the output.
- The DUDE true-text set is 47 documents and 190 questions, because 20 "born-digital" documents were really scans with a hidden OCR layer.
- DUDE has visual questions, so 100 isn't reachable. List answers need every item. The official scorers are used as they are (DUDEeval ANLS 0.5 with Hungarian matching for lists, olmOCR's checks). DUDE documents are short (median 2 pages) and a few are Dutch or French. OmniDocBench's English pages are mostly clean renders, with 6 blurry scans.
- The sample DUDE labels were out of date: the official release changes 206 answers, labels 22 list questions and drops 21 questions.

Tesseract went at this point. LlamaParse then PyMuPDF covers it, and Tesseract was the weakest of the three.

Bugs caught before freezing: answers matched as substrings ("5" inside "15"), now whole words; empty contexts earned page credit; a reused loop variable let handwritten pages back in (97 PDFs instead of 33); a wrong OmniDocBench result filename.

The freeze covers 2,634 files, manifest sha256 `ac5a5462e77d69b9…`. Two builds came out byte-identical, the scorer self-check passed, a one-byte change was refused, the restore was accepted and a re-freeze was refused.

Tracks: `olmocr` (514 pages, 3,012 checks), `omnidoc` (755 pages), `dude_ocr` (146 pages), `dude_retrieval_pooled` (220 questions), `dude_qa_original` (390), `dude_qa_true_text` and `dude_qa_image_only` (181 each). DUDE question types: 201 extractive, 153 abstractive, 19 list/extractive, 3 list/abstractive, 14 not answerable.

## 25 Nov: what the benchmark measures

No LLM tracks. The scoring is all fixed code, no LLM judge. Without an LLM the adapter returns the passages it found (or abstains), so OCR quality, answer-in-passages@5, right-page@5 and abstention are measurable. ANLS and abstractive answers aren't.

## 25 Nov: LlamaParse credits

LlamaParse costs exactly 3 credits a page (1,116 credits for 372 pages measured). A full benchmark pass is 1,807 pages, about 5,420 credits, out of the 10,000 free.

The parse cache key hashed `document_service.py`, so any edit to that file would have re-parsed everything for ~5,400 credits. The key is now a fixed `PARSE_CACHE_ID`, and a missing API key stops the run instead of caching PyMuPDF output as if it were LlamaParse.

Text cleaning also ran before caching, so LlamaParse's raw output was lost. LlamaParse keeps its own 48-hour cache for the same file and settings, so I tested a 1-file and a 10-file re-fetch while watching the credit counter. It didn't move. So I saved the raw responses (markdown plus per-page JSON) for all 1,416 PDFs for free, about 49 MB. Replaying them reproduces all 1,416 baseline parses character for character.

The cache now has two parts. The raw responses are fetched by hand only (`llamaparse_raw.py`). The derived pages rebuild on their own when `document_service.py` changes, for 0 credits.

## 25 Nov: baseline (`20261125T123347Z`)

| Track | Score |
|---|---|
| olmOCR overall | 0.361 (typed scans 0.557, multi-column 0.438, small text 0.296, tables 0.156: 0 of 1,020 table checks) |
| OmniDocBench | text edit distance 0.546, reading order 0.420, table TEDS 0.0, formula edit distance 1.0 |
| DUDE OCR | page edit distance 0.889, word F1 0.184 (single-page documents 0.813, pages 2+ 0.0) |
| Pooled retrieval | document 0.505, answer 0.295, page 0.414 |

## 25-26 Nov: text cleaning and page numbers

`clean_text` collapsed newlines and deleted `|`, curly quotes, dashes and maths symbols, which wrecked tables and formulas. And LlamaParse's `load_data()` pages have no page number, so every page landed on page 1 and every citation said page 1.

LlamaParse itself reads tables fine: 177 of 188 table PDFs had intact tables in its raw output, 10 came back as headings or lists, and 1 came back as a description of the page.

Fix: `clean_text` only tidies whitespace, and pages come from LlamaParse's per-page JSON. Result (`20261126T091206Z`): olmOCR 0.361 to 0.497 (tables 0.156 to 0.698, table checks 0% to 64.2%). OmniDocBench text edit distance 0.546 to 0.347, TEDS 0 to 0.481, table edit distance 1.0 to 0.641, formulas 1.0 to 0.501, reading order 0.420 to 0.389. DUDE OCR edit distance 0.889 to 0.391, word F1 0.184 to 0.857 (pages 2+ from 0.0 to 0.861).

Not fixable in my code: LlamaParse's LLM mode rewrites dense or old pages (adds headings, reformats, stops at about 3,500 characters on dictionary pages). That needs different settings and a paid re-fetch, so it's deferred.

## 26-27 Nov: Weaviate port clash

V2's Weaviate container (restart on failure) grabbed port 8081 whenever Docker started, and the tests briefly wrote into it. I stopped V2's container (its data stays) and run this project's own.

## 26 Nov: chunking

900-character windows with 150 overlap, cut at the last paragraph, line, sentence or word break. The overlap now starts at a line break if there is one (before, it started mid table row). Anything over the embedder's token limit gets halved; about 30% of chunks were over MiniLM's 256 tokens, now none of 2,938 are. Pooled: 0.527/0.327/0.486 to 0.564/0.296/0.505 (document/answer/page).

## 26 Nov: hybrid search

One search function, `retrieval.py`, used by both the app and the benchmark, so what's measured is what runs. Weaviate hybrid search, BM25 plus vectors, alpha 0.5, ranked fusion (the same as RRF with k=60), duplicates dropped on their first 100 characters, and the cosine recomputed for the relevance gate. Pooled with MiniLM went to 0.641/0.350/0.605.

## 26 Nov: answer layer

A strict prompt, the Groq cascade, a fixed "not found" with no LLM call below the cutoff, the top 3 passages quoted when no LLM answers, and chat titles from the first 8 words. Gemini, tenacity, Tesseract, pytesseract and tiktoken removed. MiniLM's cutoff came out at 0.20/0.21 with the p90 rule (see the cutoff section below). With MiniLM, about 16% of real questions were wrongly refused.

## 27 Nov: repo cleanup

251 changed files, 132 of them v1's Chroma files. Removed a deploy script that held a server address and a sample scan. Kept Alembic (it evolves the schema without losing data) and Docker (one command for Postgres and Weaviate; Weaviate's free cloud sandbox expires after 14 days).

## 27 Nov: embedding model

From MTEB (eng, v2), retrieval nDCG@10 over its 10 retrieval tasks, computed from the official results repo: Qwen3-Embedding-0.6B 61.8, jina-v5-nano 58.8 (non-commercial licence, custom code), arctic-m-v2 58.4 (custom code), granite-embedding-english-r2 56.4, embeddinggemma-300m 55.7 (gated, 2K context), granite-small-english-r2 53.9, bge-small 55.4 (9 tasks only, 512 tokens), MiniLM 42.9.

Then four of them on my data, on CPU, same code, each with its cutoff calibrated by the same p90 rule:

| | MiniLM | granite-small-r2 | granite-r2 | Qwen3-0.6B |
|---|---|---|---|---|
| Size / dims | 23M / 384 | 48M / 384 | 149M / 768 | 596M / 1024 |
| CPU chunks/s, query time | 95, 3 ms | 35, 7 ms | 12.5, 24 ms | 1.6, 91 ms |
| Cutoff | 0.21 | 0.74 | 0.73 | 0.23 |
| Pooled doc / answer / page | 0.609/0.336/0.573 | 0.636/0.364/0.605 | 0.627/0.368/0.591 | 0.682/0.396/0.641 |
| Single-doc answer / page | 0.527/0.823 | 0.568/0.886 | 0.586/0.918 | 0.568/0.891 |
| Wrongly refused | 16.8% | 6.4% | 6.1% | 7.2% |
| Not-answerable refused | 4/14 | 1/14 | 1/14 | 2/14 |

Picked granite-small-r2. It ties granite-r2 within noise at three times the speed. Qwen3 retrieves best, but 1.6 chunks a second is too slow for a CPU server (five 100-page PDFs would take about 20 minutes).

## 27 Nov: tables and silent data loss

pdfplumber tables skipped the chunker, up to 8,246 characters each: MiniLM cut them at 256 tokens and granite ran out of memory. They now go through the same splitter. That cost MiniLM some pooled document hits (0.641 to 0.609), because lots of small table chunks compete, but the old behaviour was broken.

Worse, `add_chunks` swallowed errors and returned 0, so an upload could report success with no vectors, and the same-hash path linked a document before writing its vectors. Now any failure raises, the job is marked failed, the failed upload's vectors are removed, and linking happens after the vectors are in. There's a test that forces the write to fail.

Apple's MPS also ran out of memory, so the embedder runs on CPU by default (the server has no GPU anyway). The run that hit this is kept, renamed `20261127T114556Z_95969d4_INVALID`.

## 27 Nov: chunk size

900 was set for MiniLM's 256-token window, so I tested four sizes with the new embedder:

| Chunk/overlap | Pooled doc / page | Single-doc page | Wrongly refused | Image-only page / refused |
|---|---|---|---|---|
| 600/100 | 0.659/0.618 | 0.918 | 4.5% | 0.911 / 5.8% |
| 900/150 | 0.636/0.605 | 0.886 | 6.4% | 0.884 / 8.7% |
| 1500/250 | 0.654/0.614 | 0.923 | 4.0% | 0.902 / 7.5% |
| 2500/400 | 0.627/0.577 | 0.927 | 4.8% | 0.902 / 8.1% |

This is where the no-overfit rule became permanent. I kept 900/150. There's no trend (a dip in the middle is noise), one pooled question is worth 0.45 points, and everything from 600 to 1500 sits in the 200-400 token range published chunking studies support. 2500 was the only clear loser. 1500 would also cut free Groq answers from about 130 to about 80 a day per model. Chunk size and overlap can be overridden with environment variables.

## 30 Nov: gaps left, and the page cap

Six gaps were left: follow-ups, tables indexed twice, no reranker, a cutoff calibrated on benchmark documents, large PDFs silently cut off past 2,000 chunks, and LlamaParse summarising pages. I fixed tables after checking prior art, checked whether a reranker was needed, found outside documents for the cutoff, put a limit on uploads, and deferred follow-ups and summarising.

Upload limits: 30 pages per PDF (3 credits a page), an unreadable PDF is refused, and the 2,000-chunk cap fails the upload instead of quietly indexing half of it. Existing limits: 5 PDFs per chat, 50 MB.

## 30 Nov: duplicate tables

Every fix I found (a dev.to post, a ragflow PR, an unstructured issue) removes the second copy. So option A: LlamaParse tables only. Pooled went 0.636/0.364/0.605 to 0.659/0.386/0.623, but single-doc answer/page dropped from 0.568/0.886 to 0.545/0.882 and wrong refusals rose from 6.4% to 8.8%. In 4 of the 7 questions it lost, the answer was in pdfplumber's table and nowhere in LlamaParse's output. pdfplumber was catching what LlamaParse dropped.

So option C: keep a pdfplumber table only when its words aren't already on LlamaParse's page. It's kept when 10% or more of its distinct words are missing (a rule of thumb, not tuned). Result, with the 0.73 cutoff: pooled 0.659/0.382/0.623, single-doc answer/page 0.586/0.918, wrong refusals on original/image-only/true-text 4.3%/5.8%/6.9% (were 6.4/8.7/11.0). C kept A's pooled gain and got back what A lost.

## 30 Nov: a reranker for ordering

A test on the FastAPI docs showed +0.18 MRR on title-like questions, nothing on exact names and codes, and little on small document sets, at about 1.7 seconds a query on one CPU thread. I measured the headroom on the pooled index (`backend/calibration/rerank_headroom.txt`): right page in the top 5 0.627, top 6 0.650, top 10 0.668, top 20 0.741. A perfect reranker over the top 20 could add 9 points at most, realistically 3-4, and less in a real chat with up to 5 PDFs. Skipped.

## 30 Nov: the cutoff, from outside documents

The cutoff had been calibrated on benchmark documents, which breaks my own rule. I downloaded SafeDocs (Digital Corpora, CC-MAIN-2021-31, `0000.zip`, 1.27 GB, 1,000 web PDFs) and took 100 random English PDFs with a text layer, 1 to 30 pages, none in the benchmark (checked by hash), read with PyMuPDF for 0 credits. Then 40 generic off-topic questions against each, as its own chat: 4,000 questions. Cutoff = p90 of the best cosine, rounded down to 0.01.

Result (`backend/calibration/cutoff.txt`): p50 0.706, p90 0.739, p95 0.751, max 0.849. So 0.73. The benchmark-based value had been 0.74, so it hadn't been overfit. The script is `backend/calibration/calibrate_cutoff.py`.

0.73 looks high, but cosine values depend on the model. granite-small squeezes scores into a high band (the off-topic median is 0.706), while MiniLM's cutoff by the same rule was 0.21. The options were no threshold (the LLM decides, which I won't do), a per-model calibrated cutoff (this) or a reranker score cutoff (tested below).

## 30 Nov: stale chunks from hash reuse

Manual testing gave bad answers. Uploads reuse chunks by file hash, and a document I'd uploaded on 24 Nov was being reused from before every fix: 2 huge chunks (2,748 and 5,781 characters), all on page 1, newlines flattened. The same session also showed a field missing from LlamaParse's old output, follow-ups failing, a sum refused and then calculated, small talk answered with "the passages do not contain", 【1】 style citations from gpt-oss, and "hi" during processing answered with "Upload a PDF first".

Storing a pipeline version with each document would fix reuse properly. I reset all the data instead, since nothing goes live until the system is done: 6 chats, 44 messages, 2 documents and 6 collections. Known limit: after any pipeline change, reset again before launch.

## 30 Nov - 1 Dec: follow-up questions

Option A was to rewrite a follow-up into a standalone question with the LLM. On IBM's MTRAG (SemEval-2026 Task 8), a minimal rewrite takes recall@5 from 0.483 to 0.527, a FlanT5 rewrite does worse (0.463), and the winning 5-rewrite fusion gets 0.607. Option B is no LLM: search again with the previous question added.

I built A first (temperature 0, the earlier questions plus the last 2 answers cut to 600 characters) and had to tighten the prompt when it copied figures into the rewritten question. Then I took it out. It put the LLM in the retrieval path, which breaks the first rule, and the answer call was also getting the last 10 messages.

What runs now: search the message alone. If nothing clears the gate, search again with the previous 1, then 2, then 3 questions in front of it. Earlier answers are never used. The LLM gets only the rules, the passages and the question, plus a "Follow-up to:" line naming the earlier questions.

## 30 Nov: questions per chat

About 3-4K tokens per question, so 30-question chats fit, and three models give roughly 150-170 questions a day in total. 30 questions per chat; after that the visitor is told to start a new chat. A thorough demo is 5-15.

## 30 Nov - 1 Dec: fragments, and a cross-encoder gate

With granite-small, very short text scores about 0.75 against anything: "and that?" 0.72-0.77, "hi" 0.75-0.78, "what grade" 0.74-0.78, against about 0.68 for a full off-topic sentence. The 0.73 gate was calibrated on full sentences, so it doesn't stop fragments, and the follow-up fallback rarely fires for the messages it's meant for.

Keyword evidence, spotting follow-ups by their form, or relative scores all felt like patches. A cross-encoder as the relevance judge is the standard answer, and reranker cutoffs have to be calibrated per model, so I tested two (ms-marco-MiniLM-L6-v2 and mxbai-rerank-xsmall-v1) against the same outside noise: 4,000 off-topic questions plus 2,000 fragments (`backend/calibration/reranker.txt`).

At each model's p90 cutoff, the share of real benchmark questions wrongly refused was 40.2% for MiniLM-L6, 58.7% for mxbai and 4.3% for cosine. That first comparison wasn't fair (cosine's own p90 on this noise would be 0.771, not the live 0.73), so I compared again at matched noise levels:

| Noise let through | 5% | 10% | 20% | 30% |
|---|---|---|---|---|
| Off-topic: MiniLM-L6 / mxbai / cosine | 19.6 / 39.4 / 9.4 | 13.9 / 32.4 / 7.0 | 11.0 / 23.6 / 3.2 | 9.4 / 17.2 / 1.9 |
| Fragments: MiniLM-L6 / mxbai / cosine | 51.2 / 75.3 / 39.7 | 47.7 / 71.0 / 33.2 | 42.9 / 63.0 / 25.7 | 40.2 / 57.9 / 23.1 |

(Real questions wrongly refused, %.) Cosine wins at every level, and no score separates fragments from short real questions; the information just isn't in the text. So the follow-up fallback stays as best effort, the reranker models are deleted, and there's a hint under the input: "Ask complete questions for best results, priority is to show actual grounded results instead of just guessing."

## 30 Nov: does this beat ChatGPT?

On answer quality, no: it doesn't see the whole document, follow-ups are weaker, it can't do arithmetic or read images, and it isn't a conversation. What it has: citations you can check, refusing instead of guessing (when the gate works), measurement on a frozen benchmark, deterministic and debuggable behaviour, low cost and full control. Grounded, cited, refuses when unsure, measured, built cheaply.

## 1 Dec: where the scores stand

| Score, 0-100 | 25 Nov (v1) | Now |
|---|---|---|
| olmOCR overall | 36.1 | 49.7 |
| olmOCR tables | 15.6 | 69.8 |
| OmniDocBench text (100 minus edit distance) | 45.4 | 65.3 |
| OmniDocBench table structure (TEDS) | 0.0 | 48.1 |
| OmniDocBench formulas (100 minus edit distance) | 0.0 | 49.9 |
| DUDE page text, word F1 | 18.4 | 85.7 |
| Pooled, right document | 50.4 | 65.9 |
| Pooled, answer in passages | 29.5 | 38.2 |
| Pooled, right page | 41.4 | 62.3 |

The plain average of these nine goes from 26 to 59. That index is mine, not a published one.

Single-doc, on original / image-only / true text: right page 91.8/92.0/88.4, answer in passages 58.6/60.7/61.6, wrongly refused 4.3%/5.8%/6.9%, unanswerable questions correctly refused 7.1%/12.5%/12.5%. That last one is the weak spot (8-14 questions per track).

## 1-7 Dec: reading the text layer first (removed)

LlamaParse's LLM mode can drop or rearrange text on digital pages that already have exact text in them. Mixing PyMuPDF text into pages where LlamaParse missed words would have been a patch, so I looked at how others route pages: Unstructured's auto mode (plain extraction only for pages with text and no images or tables), PyMuPDF4LLM (embedded text unless it's missing or garbled), Docling (OCR only on image regions). Text-layer extraction is weaker on tables, though: 63% for pymupdf4llm against 70.8% for Docling on olmOCR tables in one test.

Three designs went through the benchmark: LlamaParse for everything (`20261201T160933Z`), Unstructured-style routing (`T172820Z`) and pymupdf4llm-style routing (`T182103Z`). The OCR tracks were identical (only 1 of 1,269 pages had a text layer). Pooled 65.9/38.2/62.3 against 65.5/38.2/61.4 and 65.0/40.0/62.3. Original QA answer/page/refused 58.6/91.8/4.3 against 58.6/91.4/4.3 and 58.2/92.3/6.7. Noise.

On 185 digital DUDE pages, LlamaParse kept a median 92.5% of the text layer's distinct words (p10 61%, and 8.1% of pages kept under half). The worst pages had a garbage OCR text layer, like a 1950s timetable reading `0 CZ 0 03 r4;`, which LlamaParse read correctly. My "good text layer" check didn't catch garbage made of normal characters.

So LlamaParse reads every page. The routing code and its extra packages are gone (PyMuPDF stays at 1.28.2). The real fix is a better parser or LlamaParse tier, measured with a digital-PDF fidelity check the frozen benchmark doesn't have.

## 7 Dec: a new repo

The old folder pointed at a public repo with 2 commits, the first containing v1's Chroma database with stored embeddings. Recruiters read READMEs, not history, so this is a new repo with no v1 history. The v1 to v2 story goes in the README with the numbers.

## 7 Dec: frontend tools

Vite, React 19, TypeScript and Tailwind v4. I looked at ponytail, React Bits, motionsites.ai, Unsloth, hallmark, impeccable and ui-ux-pro-max. motionsites.ai is a paid prompt library for animated sales backgrounds, so no. Unsloth fine-tunes models. Its only use here would be fine-tuning the embedder, which is wrong for a general document tool: it risks overfitting and needs recalibrating. React Bits wasn't needed. prompt-kit wasn't either: native `field-sizing: content` and `scrollIntoView` covered it.

## 7 Dec: what OpenRAG is

For recruiters first; the tool itself is the proof. It lives at chat.crustgrowth.com as my personal work, with my name, GitHub and LinkedIn and nothing commercial. The first view is the tool working, with 2-3 public sample PDFs. It mustn't look like a ChatGPT clone or a SaaS landing page.

Layout: "Answer with its route". The chat is in the centre, and a rail on the right traces how the selected answer was found: searched, the relevance bar with the 0.73 mark, worded, sources. The look follows my main site: #151515, Plus Jakarta Sans, orange #F4622E, cream #C8B89A, yellow #F5C518.

Contrast: white on the orange is 3.17:1, so dark text goes on orange (5.77:1). The #666 hint text was 3.18:1, now #888 or lighter (5.15:1).

## 7 Dec: sample PDFs

Public domain or CC BY, English, 30 pages or fewer. "Attention Is All You Need" only lets its tables and figures be reproduced, and most arXiv RAG papers (Lost in the Middle, Lewis et al., a RAG survey, FiD, HyDE, ColBERT, DPR, MTEB) carry arXiv's non-exclusive licence. A GAO report blocked scripted downloads.

Chosen: RAPTOR (ICLR 2024, CC BY 4.0, 23 pages, 8 tables), NIST SP 1300, the CSF 2.0 small business quick-start guide (US government work, 9 pages), and the Wright brothers' US patent 821,393 (1906, public domain, 10 scanned pages with a garbled OCR layer, which tests the scan path). They go through the same pipeline and limits as uploads.

## 7 Dec: citations are the system's job

The LLM was still placing the [n] markers, and the prompt still asked it to "say so if the passages don't contain the answer", which is a judgement. Both gone. `attribution.py` throws away any markers the LLM writes, embeds each sentence with granite-small and cites it to the closest passage (plain argmax, no threshold) that also contains every number in the sentence. If no passage has them all, the sentence gets `[?]`, shown as "not in your documents". In the test, the LLM wrote `[7]` and invented "45 days"; the system output `[1]` and `[?]`.

Limits: a sentence that merges two passages gets cited to one, and a number that happens to appear in junk text passes the check.

Each bot reply saves its sources and route in `messages.details` (migration 0002): passages searched, best cosine, the gate, whether something was found, follow-up questions used, the model, and how many sentences were unsupported. A reloaded chat keeps its citations and its rail.

## 7 Dec: uploads read with the wrong parser

A scanned document came back with sources full of symbol junk, and the LLM answered from it. Two causes.

LlamaParse keeps one `httpx.AsyncClient` tied to the first call's event loop, so every later call failed with "Event loop is closed" and every upload after the first fell back to PyMuPDF. The client is now reset before each parse.

And the fallback read the scan's own OCR layer, which was junk. Now, if LlamaParse fails and any page is a scan, the upload fails with a clear message instead of indexing junk. A page counts as a scan when one image covers half of it or more and it has under 20 visible characters (scanner OCR text is invisible, render mode 3). The first version checked only the image and wrongly flagged NIST's designed pages, which have full-page background images. With the visible-text condition: Wright yes, RAPTOR no, NIST no.

## 7 Dec: model loading race

"Cannot copy out of meta tensor" on upload: two threads (a delete and an upload) loaded the embedding model at the same moment, and model loading isn't thread-safe. All the shared objects are now built under one lock, and the models load at startup. Four concurrent loads give one working model.

## 7 Dec: sources

Only the passages the answer actually cites come back, renumbered 1 to n in the order they're first cited. This happens in the backend, so saved chats are clean too. Source cards render the passage's markdown instead of showing raw `#` and `|`.

## 7 Dec: an answerability model (removed)

The gate measures topic, not answers. A question about a field that isn't in a document scored 0.82 against the right section, and "who landed on the moon first" scored 0.76 against an exam report (about 10% of off-topic questions pass by design). The LLM then decided "not found", which breaks the first rule.

I tried an extractive SQuAD 2.0 model (`deepset/roberta-base-squad2`) to decide whether any passage holds an answer span, using the model's own rule (best span beats "no answer"), nothing tuned. On three hand checks it got two right and one wrong: it found a name for a field that wasn't there, a known SQuAD 2.0 weakness.

Benchmark (`20261207T113916Z_HEAD`):

| Track | Not-answerable refused | Wrongly refused |
|---|---|---|
| Original | 7.1% to 85.7% | 4.3% to 59.6% |
| Image-only | 12.5% to 100% | 5.8% to 57.2% |
| True text | 12.5% to 100% | 6.9% to 67.1% |

Extractive questions refused went from 8 of 201 to 108; abstractive from 7 of 153 to 104. Hugging Face's standard QA pipeline gave the same results on 6 refused questions, so it wasn't my code. The model was trained on Wikipedia paragraphs and rejects real document questions about layout, tables and figures ("top right corner of the first page", "which box", "last image"). The scores overlap (the moon question -6.6, answerable ones -3 to -4), so no clean cutoff exists, and picking one from the benchmark would be overfitting. Removed, model deleted, the run kept as evidence. It also refused bare keyword queries like "bid security" while it was live, and I had it switched on before its benchmark finished. Measure first.

The proper fix is a document-QA model that reads page images and layout (LayoutLM, DocVQA). That's a separate project.

## 7 Dec: frontend behaviour

The rail is hidden until it's used and slides in when a question is sent. The chat column glides to its new centre using transform only. The rail opens only when the chat has a PDF, but messages can still be sent without one. Its steps play back in order about 320 ms apart (dot, text, line, the gate bar filling, then sources), with a pulsing dot while searching. Reduced motion turns all of it off.

A reload no longer flashes the empty first screen. The first screen is a two-line heading, "Free for everyone, no account, no tracking.", and two big tiles: "Upload a PDF" (also takes a dropped file) and "Try a sample" (swaps in place to the three samples and a Back button). The composer sends on Enter and shows the hint and "n of 30 questions". Errors stay until dismissed.

## 8 Dec: chat titles

A new chat is named by the first question straight away. After the answer has gone out, a background LLM call writes a short title from the PDF names and the question, and the frontend picks it up a few seconds later. Wording only, so it fits the first rule. If the chat is deleted while that call is running, the rename is a conditional update that matches nothing (this was a real crash, caught by Sentry, now covered by a test).

## 8 Dec: daily scan allowance

12 recruiters a day each uploading a 30-page PDF is 360 pages, so that's the daily LlamaParse allowance. It's counted in Postgres in one statement, so a restart doesn't reset it and two uploads can't both slip past. Documents already parsed cost nothing. When it's used up, PDFs with real text are read with PyMuPDF and scanned ones are refused until the next day, with that reason given.

## 8 Dec: telling the visitor when something's degraded

A bar under the header says when results are affected: the scan allowance nearly or fully used up, LlamaParse out of credits or not responding, the main Groq model at its limit (a smaller backup is answering), or no model answering (the passages are shown instead). Each notice clears itself after the next successful call. The rail also says when an answer came from the backup model.

The out-of-credits notice is recognised by the wording of LlamaParse's error, which I haven't seen for real yet. There's a todo in the code to check it.

## 8 Dec: errors

Every failure reaches the visitor as the actual problem in plain words: which limit, which service, what to do next. Never a raw exception or a status code. A failed upload names the step that failed. Expected refusals (too long, scanned with no scan reader) aren't reported as bugs; everything else is.

Problems reach me through Sentry, free tier, errors only. It covers backend crashes, failed uploads, each new degraded notice, the allowance running out, frontend crashes and the backend being unreachable, and each problem alerts once, not on every request. Nothing a visitor typed or uploaded is sent: no request bodies, no local variables (they hold document text), no SQL values, no IPs. UptimeRobot will check the site and `/health` every 5 minutes once it's live; `/health` returns 503 when Postgres or Weaviate is down.

## 8 Dec: samples ship pre-parsed

The three samples were parsed once through LlamaParse (42 pages, about 126 credits). Their chunks are saved in `backend/samples/seed.json` and loaded on startup when missing, so a fresh database, a reset or a fork offers the samples for 0 credits.

## 8 Dec: lists had no citations

"What are the six functions?" got a correct bullet list with no citations and no sources. The citation step skips lines under 3 words, so a list of short items had nothing citable. A run of short list items is now cited as one block, like a table, with the same number check.

## 8 Dec: benchmark made public

The benchmark code, the frozen question set (about 2 MB of excerpts, credited to DUDE under CC BY 4.0, olmOCR-bench under ODC-BY and OmniDocBench under Apache-2.0 for non-commercial research) and every run's summary are public. Without them "26 to 59" is just a claim. The datasets themselves (3.2 GB), the LlamaParse cache and the per-question outputs stay local; `fetch.py` downloads the datasets again. The calibration scripts and their results are public too; the SafeDocs PDFs aren't.

The frozen files keep their original comments. Editing them would break the manifest and the point of freezing.

## 8 Dec: cleanup

Removed things nothing used: a live-update endpoint the frontend never called, a rename endpoint with no button, the database pool sized for it, helpers and fields nobody read, checks for libraries that are required anyway, and a metadata cleaner left over from ChromaDB that mangled filenames. Print statements became logging. Comments are only kept for decisions, todos and gotchas.

## 8 Dec: production setup

The target is a small VPS (1 CPU, 4 GB) that already has a reverse proxy in front of other things. So OpenRAG doesn't bring its own web server: one container serves the API and the built frontend on `127.0.0.1:8090`, and the existing proxy forwards the domain to it. That saves a container and some memory.

Measured at rest: backend with the embedder loaded about 710 MB, Weaviate about 150 MB, Postgres about 75 MB. Weaviate gets a 400 MB memory limit, Postgres small buffers, and PyTorch one thread, since there's one CPU. The image installs CPU-only PyTorch, otherwise pip pulls the CUDA build.

The old dev compose file published Postgres and Weaviate on every network interface, with Postgres using the password "postgres". On a public server that's an open database. Dev now binds them to localhost; production doesn't publish them at all and refuses to start without a real password.

Chats and their PDFs are deleted 7 days after the last message, checked every 6 hours, and deleting a chat also deletes any PDF no other chat uses. The samples are never deleted. The site said "no tracking", and keeping people's files forever didn't fit that. The API docs are off in production.

## Mistakes and what they taught me

| What happened | Lesson |
|---|---|
| A bulk replace made the `api()` helper call itself; I guessed CORS twice | Read the console before guessing; a build isn't a test |
| Started evaluating on another project's legal data | Borrow settings, never data |
| Misread parts of the benchmark datasets (handwriting, style checks, outdated labels) | Check every claim against the data before freezing |
| Cached cleaned text and lost LlamaParse's raw output | Cache raw responses, derive the rest |
| Thought the benchmark was stuck (OmniDocBench scoring takes 44-48 min) | Estimate from a full run, not a partial one |
| Out-of-memory errors exposed silent vector-write failures | Never swallow storage errors; a failed upload must fail |
| Hash reuse served stale chunks | Reset data after pipeline changes until reuse is versioned |
| Built an LLM query rewrite, then a prompt that let the LLM cite | Check every feature for hidden LLM decisions before building |
| Compared the cross-encoder against a cutoff that wasn't matched | Compare gates at the same noise level |
| A scroll effect returned a Promise to React (blank page) | Effect bodies in braces |
| An effect ran twice under StrictMode (two empty chats) | Guard one-time effects |
| LlamaParse's event-loop bug plus a junk fallback | A fallback must not quietly index worse data |
| Two threads loaded the model at once | Load models under a lock, at startup |
| Turned the QA model on before its benchmark finished | Measure before enabling; the benchmark caught a 60% false-refusal rate |
| A government site blocked scripted downloads | Pick another source, don't fake a browser |
| A background task crashed when its chat was deleted | Background work must expect its rows to be gone |

## Benchmark runs

| Run | What |
|---|---|
| 20261125T123347Z | Baseline, the original system |
| 20261126T091206Z | Text cleaning and page numbers (OCR tracks) |
| 20261126T112847Z, T113246Z | Pooled, MiniLM: 900-character chunks (vector only), then hybrid search |
| 20261126T113925Z | Full snapshot: MiniLM, hybrid, answer layer |
| 20261127T112211Z, T113159Z, T113607Z | First embedder runs on MPS, replaced by the CPU runs |
| 20261127T114556Z_INVALID | Silent vector-write failures |
| 20261127T115709Z, T120544Z, T121612Z, T123640Z | CPU embedder comparison: MiniLM, granite-small, granite-r2, Qwen3 |
| 20261127T133254Z, T134217Z, T135144Z | Chunk sizes 600, 1500, 2500 |
| 20261130T113023Z | Tables, option A |
| 20261130T130941Z | Tables, option C, plus cutoff 0.73 |
| 20261201T160933Z, T172820Z, T182103Z | Parsing: LlamaParse for everything, Unstructured-style, pymupdf4llm-style |
| 20261207T113916Z_HEAD | QA answerability model (removed) |

The runs are tagged `95969d4`, a commit in the old repo; nothing was committed during the rebuild.

## The system now

- Parsing: LlamaParse for every page (JSON pages, real page numbers), 360 pages a day. PyMuPDF only for PDFs with a real text layer; scans are refused when LlamaParse can't read them. pdfplumber tables are added only when LlamaParse missed 10% or more of their words. Limits: 30 pages, 50 MB, 5 PDFs per chat, 2,000 chunks.
- Chunks: 900/150 characters, cut on line breaks, fitted to the embedder.
- Embedding: granite-embedding-small-english-r2 on CPU, loaded at startup under a lock.
- Search: Weaviate hybrid, BM25 plus vectors, alpha 0.5, rank fusion, top 6.
- Gate: best cosine 0.73 or more (SafeDocs p90). Below it, a fixed reply and no LLM call.
- Follow-ups: the message alone, then with the previous 1-3 questions. Answers are never used.
- LLM: Groq gpt-oss-120b, then 20b, then qwen3.8-27b. Gets the rules, the passages and the question, writes plain text.
- Citations: placed by the system (embedding match plus a number check, `[?]` when unsupported); short list items cited as a block. Only cited sources come back.
- Fallback: the top 3 passages, quoted, when no model answers.
- Limits: 30 questions per chat, 60 messages an hour and 10 uploads a day per browser. Chats and their PDFs are deleted after 7 days.
- Monitoring: Sentry for errors, UptimeRobot for uptime, notices on screen when something is degraded.
- Frontend: React 19, TypeScript, Tailwind v4, Vite.
- Deploy: one Docker Compose stack behind nginx, about 1 GB of RAM at rest.
- Tests: 27 backend tests against real Postgres and Weaviate.

## Known limits

1. On-topic questions the documents can't answer still reach the LLM. Only 7-12% of unanswerable questions are refused. The fix is a layout-aware document-QA model.
2. LlamaParse sometimes drops fields on digital pages. Needs a better parser or tier, measured with a digital-fidelity check.
3. Hash reuse serves stale chunks after pipeline changes. Reset before launch, or version the reuse.
4. Fragments and small talk ("hi") get an LLM reply; follow-ups are best effort; summaries only see the top 6 passages.
5. The number check can pass on numbers that happen to be in junk text, and a sentence mixing two passages is cited to one.
6. Rate limits, upload progress and notices live in memory, so one server process only.
