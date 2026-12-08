# Benchmark run 20261127T135144Z_95969d4

manifest `ac5a5462e77d69b9`

```json
{
 "system": "chatbot-memory askai (current pipeline)",
 "git_commit": "95969d46e7a1c77435d63fcdbb6649cea5824ed8",
 "app_dirty": true,
 "parser": "LlamaParse (JSON pages) -> PyMuPDF, + pdfplumber tables",
 "llamaparse_enabled": true,
 "embedding_model": "ibm-granite/granite-embedding-small-english-r2",
 "vector_store": "Weaviate",
 "chunk_size": 2500,
 "chunk_overlap": 400,
 "top_k": 6,
 "llm": "none (search-only answers)",
 "retrieval": "hybrid BM25 + MiniLM, ranked fusion",
 "relevance_min_similarity": 0.73
}
```

## dude_retrieval_pooled

```json
{
 "questions": 220,
 "doc_hit@5": 0.6273,
 "answer_in_context@5": 0.3636,
 "page_hit@5": 0.5773,
 "page_labelled_questions": 220,
 "seconds": 163
}
```

## dude_qa_original

```json
{
 "questions": 390,
 "errors": 0,
 "anls": 0.0026,
 "anls_by_answer_type": {
  "abstractive": 0.0,
  "extractive": 0.0,
  "list/abstractive": 0.0,
  "list/extractive": 0.0,
  "not-answerable": 0.0714
 },
 "anls_by_doc_kind": {
  "mixed": 0.0,
  "other": 0.0,
  "scan+ocr-layer": 0.0,
  "scan-image-only": 0.0,
  "vector-text": 0.0055
 },
 "not_answerable_correct": 0.0714,
 "not_answerable_n": 14,
 "false_abstain_rate": 0.0479,
 "answer_in_reply": 0.5319,
 "answer_in_context@5": 0.5955,
 "page_hit@5": 0.9273,
 "seconds": 190
}
```

## dude_qa_image_only

```json
{
 "questions": 181,
 "errors": 0,
 "anls": 0.0055,
 "anls_by_answer_type": {
  "abstractive": 0.0,
  "extractive": 0.0,
  "list/abstractive": 0.0,
  "list/extractive": 0.0,
  "not-answerable": 0.125
 },
 "anls_by_doc_kind": {
  "vector-text": 0.0055
 },
 "not_answerable_correct": 0.125,
 "not_answerable_n": 8,
 "false_abstain_rate": 0.0809,
 "answer_in_reply": 0.5723,
 "answer_in_context@5": 0.625,
 "page_hit@5": 0.9018,
 "seconds": 74
}
```

## dude_qa_true_text

```json
{
 "questions": 181,
 "errors": 0,
 "anls": 0.0055,
 "anls_by_answer_type": {
  "abstractive": 0.0,
  "extractive": 0.0,
  "list/abstractive": 0.0,
  "list/extractive": 0.0,
  "not-answerable": 0.125
 },
 "anls_by_doc_kind": {
  "vector-text": 0.0055
 },
 "not_answerable_correct": 0.125,
 "not_answerable_n": 8,
 "false_abstain_rate": 0.0983,
 "answer_in_reply": 0.578,
 "answer_in_context@5": 0.6339,
 "page_hit@5": 0.8839,
 "seconds": 75
}
```
