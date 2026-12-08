# Benchmark run 20261126T091206Z_95969d4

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
 "seconds": 3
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
 "seconds": 2915
}
```

## dude_ocr

```json
{
 "pages": 146,
 "mean_page_ned": 0.3908,
 "mean_page_word_f1": 0.857,
 "seconds": 0
}
```

## dude_retrieval_pooled

```json
{
 "questions": 220,
 "doc_hit@5": 0.5273,
 "answer_in_context@5": 0.3273,
 "page_hit@5": 0.4864,
 "page_labelled_questions": 220,
 "seconds": 155
}
```
