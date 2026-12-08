# Benchmark run 20261126T112847Z_95969d4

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
 "chunk_size": 900,
 "chunk_overlap": 150,
 "top_k": 15,
 "llm": "gemini-3.8-flash"
}
```

## dude_retrieval_pooled

```json
{
 "questions": 220,
 "doc_hit@5": 0.5636,
 "answer_in_context@5": 0.2955,
 "page_hit@5": 0.5045,
 "page_labelled_questions": 220,
 "seconds": 159
}
```
