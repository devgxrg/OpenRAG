# Benchmark run 20261125T123347Z_95969d4

manifest `ac5a5462e77d69b9`

```json
{
 "system": "chatbot-memory askai (current pipeline)",
 "git_commit": "95969d46e7a1c77435d63fcdbb6649cea5824ed8",
 "app_dirty": true,
 "parser": "LlamaParse -> PyMuPDF -> Tesseract, + pdfplumber tables",
 "llamaparse_enabled": true,
 "embedding_model": "all-MiniLM-L6-v2",
 "vector_store": "Weaviate (dense, cosine)",
 "chunk_size": 1000,
 "chunk_overlap": 200,
 "top_k": 15,
 "llm": "gemini-3.8-flash"
}
```

## olmocr

```json
{
 "pass_rate_by_split": {
  "long_tiny_text": 0.2956,
  "multi_column": 0.4377,
  "old_scans_typed": 0.5568,
  "tables": 0.1556
 },
 "score": 0.3614,
 "tests": 3012,
 "parse_engines": {
  "llamaparse": 514
 },
 "seconds": 5997
}
```

## omnidoc

```json
{
 "text_edit_dist": {
  "ALL_page_avg": 0.5457174493522506,
  "edit_whole": 0.6838299385235284,
  "edit_sample_avg": 0.9066475527545169
 },
 "table_TEDS": {
  "all": 0.0
 },
 "table_edit_dist": {
  "ALL_page_avg": 1.0,
  "edit_whole": 1.0,
  "edit_sample_avg": 1.0
 },
 "reading_order_edit_dist": {
  "ALL_page_avg": 0.4195365698578154,
  "edit_whole": 0.5241066364152014,
  "edit_sample_avg": 0.4195365698578154
 },
 "formula_edit_dist": {
  "ALL_page_avg": 0.9999548811966454,
  "edit_whole": 0.9999671702746534,
  "edit_sample_avg": 0.999896489448886
 },
 "pages": 755,
 "parse_engines": {
  "llamaparse": 755
 },
 "seconds": 1282
}
```

## dude_ocr

```json
{
 "pages": 146,
 "mean_page_ned": 0.8891,
 "mean_page_word_f1": 0.1844,
 "seconds": 0
}
```

## dude_retrieval_pooled

```json
{
 "questions": 220,
 "doc_hit@5": 0.5045,
 "answer_in_context@5": 0.2955,
 "page_hit@5": 0.4136,
 "page_labelled_questions": 220,
 "seconds": 124
}
```
