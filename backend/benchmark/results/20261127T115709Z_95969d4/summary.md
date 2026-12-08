# Benchmark run 20261127T115709Z_95969d4

manifest `ac5a5462e77d69b9`

```json
{
 "system": "chatbot-memory askai (current pipeline)",
 "git_commit": "95969d46e7a1c77435d63fcdbb6649cea5824ed8",
 "app_dirty": true,
 "parser": "LlamaParse (JSON pages) -> PyMuPDF, + pdfplumber tables",
 "llamaparse_enabled": true,
 "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
 "vector_store": "Weaviate",
 "chunk_size": 900,
 "chunk_overlap": 150,
 "top_k": 6,
 "llm": "none (search-only answers)",
 "retrieval": "hybrid BM25 + MiniLM, ranked fusion",
 "relevance_min_similarity": 0.21
}
```

## dude_retrieval_pooled

```json
{
 "questions": 220,
 "doc_hit@5": 0.6091,
 "answer_in_context@5": 0.3364,
 "page_hit@5": 0.5727,
 "page_labelled_questions": 220,
 "seconds": 127
}
```

## dude_qa_original

```json
{
 "questions": 390,
 "errors": 0,
 "anls": 0.0103,
 "anls_by_answer_type": {
  "abstractive": 0.0,
  "extractive": 0.0,
  "list/abstractive": 0.0,
  "list/extractive": 0.0,
  "not-answerable": 0.2857
 },
 "anls_by_doc_kind": {
  "mixed": 0.0,
  "other": 0.0,
  "scan+ocr-layer": 0.0,
  "scan-image-only": 0.0137,
  "vector-text": 0.0166
 },
 "not_answerable_correct": 0.2857,
 "not_answerable_n": 14,
 "false_abstain_rate": 0.1676,
 "answer_in_reply": 0.4548,
 "answer_in_context@5": 0.5273,
 "page_hit@5": 0.8227,
 "seconds": 150
}
```

## dude_qa_image_only

```json
{
 "questions": 181,
 "errors": 0,
 "anls": 0.0166,
 "anls_by_answer_type": {
  "abstractive": 0.0,
  "extractive": 0.0,
  "list/abstractive": 0.0,
  "list/extractive": 0.0,
  "not-answerable": 0.375
 },
 "anls_by_doc_kind": {
  "vector-text": 0.0166
 },
 "not_answerable_correct": 0.375,
 "not_answerable_n": 8,
 "false_abstain_rate": 0.2254,
 "answer_in_reply": 0.4509,
 "answer_in_context@5": 0.5,
 "page_hit@5": 0.7946,
 "seconds": 68
}
```

## dude_qa_true_text

```json
{
 "questions": 181,
 "errors": 0,
 "anls": 0.0166,
 "anls_by_answer_type": {
  "abstractive": 0.0,
  "extractive": 0.0,
  "list/abstractive": 0.0,
  "list/extractive": 0.0,
  "not-answerable": 0.375
 },
 "anls_by_doc_kind": {
  "vector-text": 0.0166
 },
 "not_answerable_correct": 0.375,
 "not_answerable_n": 8,
 "false_abstain_rate": 0.2254,
 "answer_in_reply": 0.4913,
 "answer_in_context@5": 0.4821,
 "page_hit@5": 0.7589,
 "seconds": 66
}
```
