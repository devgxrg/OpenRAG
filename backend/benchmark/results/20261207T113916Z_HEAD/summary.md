# Benchmark run 20261207T113916Z_HEAD

manifest `ac5a5462e77d69b9`

```json
{
 "system": "chatbot-memory askai (current pipeline)",
 "git_commit": "HEAD",
 "app_dirty": true,
 "parser": "LlamaParse (JSON pages) -> PyMuPDF, + pdfplumber tables LlamaParse missed",
 "pymupdf": "1.28.2",
 "llamaparse_enabled": true,
 "embedding_model": "ibm-granite/granite-embedding-small-english-r2",
 "vector_store": "Weaviate",
 "chunk_size": 900,
 "chunk_overlap": 150,
 "top_k": 6,
 "llm": "none (search-only answers)",
 "retrieval": "hybrid BM25 + dense, ranked fusion",
 "relevance_min_similarity": 0.73
}
```

## dude_qa_original

```json
{
 "questions": 390,
 "errors": 0,
 "anls": 0.0308,
 "anls_by_answer_type": {
  "abstractive": 0.0,
  "extractive": 0.0,
  "list/abstractive": 0.0,
  "list/extractive": 0.0,
  "not-answerable": 0.8571
 },
 "anls_by_doc_kind": {
  "mixed": 0.02,
  "other": 0.0,
  "scan+ocr-layer": 0.013,
  "scan-image-only": 0.0411,
  "vector-text": 0.0387
 },
 "not_answerable_correct": 0.8571,
 "not_answerable_n": 14,
 "false_abstain_rate": 0.5957,
 "answer_in_reply": 0.2447,
 "answer_in_context@5": 0.2909,
 "page_hit@5": 0.4591,
 "seconds": 286
}
```

## dude_qa_image_only

```json
{
 "questions": 181,
 "errors": 0,
 "anls": 0.0442,
 "anls_by_answer_type": {
  "abstractive": 0.0,
  "extractive": 0.0,
  "list/abstractive": 0.0,
  "list/extractive": 0.0,
  "not-answerable": 1.0
 },
 "anls_by_doc_kind": {
  "vector-text": 0.0442
 },
 "not_answerable_correct": 1.0,
 "not_answerable_n": 8,
 "false_abstain_rate": 0.5723,
 "answer_in_reply": 0.3064,
 "answer_in_context@5": 0.3482,
 "page_hit@5": 0.4821,
 "seconds": 111
}
```

## dude_qa_true_text

```json
{
 "questions": 181,
 "errors": 0,
 "anls": 0.0442,
 "anls_by_answer_type": {
  "abstractive": 0.0,
  "extractive": 0.0,
  "list/abstractive": 0.0,
  "list/extractive": 0.0,
  "not-answerable": 1.0
 },
 "anls_by_doc_kind": {
  "vector-text": 0.0442
 },
 "not_answerable_correct": 1.0,
 "not_answerable_n": 8,
 "false_abstain_rate": 0.6705,
 "answer_in_reply": 0.2254,
 "answer_in_context@5": 0.2589,
 "page_hit@5": 0.375,
 "seconds": 114
}
```
