# Benchmark run 20261130T113023Z_95969d4

manifest `ac5a5462e77d69b9`

```json
{
 "system": "chatbot-memory askai (current pipeline)",
 "git_commit": "95969d46e7a1c77435d63fcdbb6649cea5824ed8",
 "app_dirty": true,
 "parser": "LlamaParse (JSON pages, tables in markdown) -> PyMuPDF + pdfplumber tables",
 "llamaparse_enabled": true,
 "embedding_model": "ibm-granite/granite-embedding-small-english-r2",
 "vector_store": "Weaviate",
 "chunk_size": 900,
 "chunk_overlap": 150,
 "top_k": 6,
 "llm": "none (search-only answers)",
 "retrieval": "hybrid BM25 + dense, ranked fusion",
 "relevance_min_similarity": 0.74
}
```

## olmocr

```json
{
 "pass_rate_by_split": {
  "long_tiny_text": 0.2917,
  "multi_column": 0.4422,
  "old_scans_typed": 0.5568,
  "tables": 0.6978
 },
 "score": 0.4971,
 "tests": 3012,
 "parse_engines": {
  "llamaparse": 514
 },
 "seconds": 2
}
```

## omnidoc

```json
{
 "text_edit_dist": {
  "ALL_page_avg": 0.3465864326229698,
  "edit_whole": 0.5108799752976803,
  "edit_sample_avg": 0.4930232285581611
 },
 "table_TEDS": {
  "all": 0.4814830637495214
 },
 "table_edit_dist": {
  "ALL_page_avg": 0.6410694588334573,
  "edit_whole": 0.6657830477842568,
  "edit_sample_avg": 0.7141376053419298
 },
 "reading_order_edit_dist": {
  "ALL_page_avg": 0.3891071938119629,
  "edit_whole": 0.5290279878971256,
  "edit_sample_avg": 0.3891071938119629
 },
 "formula_edit_dist": {
  "ALL_page_avg": 0.5010644529295945,
  "edit_whole": 0.6147638802068535,
  "edit_sample_avg": 0.5486254989705015
 },
 "pages": 755,
 "parse_engines": {
  "llamaparse": 755
 },
 "seconds": 2998
}
```

## dude_ocr

```json
{
 "pages": 146,
 "mean_page_ned": 0.3908,
 "mean_page_word_f1": 0.857,
 "seconds": 1
}
```

## dude_retrieval_pooled

```json
{
 "questions": 220,
 "doc_hit@5": 0.6591,
 "answer_in_context@5": 0.3864,
 "page_hit@5": 0.6227,
 "page_labelled_questions": 220,
 "seconds": 144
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
 "false_abstain_rate": 0.0878,
 "answer_in_reply": 0.4734,
 "answer_in_context@5": 0.5455,
 "page_hit@5": 0.8818,
 "seconds": 166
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
 "false_abstain_rate": 0.0867,
 "answer_in_reply": 0.5491,
 "answer_in_context@5": 0.5804,
 "page_hit@5": 0.8839,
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
 "false_abstain_rate": 0.1098,
 "answer_in_reply": 0.5665,
 "answer_in_context@5": 0.5982,
 "page_hit@5": 0.8571,
 "seconds": 75
}
```
