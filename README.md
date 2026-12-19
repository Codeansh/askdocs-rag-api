# AskDocs

A backend service that answers questions over a set of technical documents
and cites the sources it used. It retrieves the most relevant chunks with
vector search (pgvector) and has an LLM answer only from them, returning
"not found" when nothing relevant exists.

## How it works
Ingest: documents → chunks → embeddings → Postgres (pgvector)
Ask: question → embedding → top-k similar chunks → prompt → LLM → answer + sources

## Stack
Python, FastAPI, PostgreSQL + pgvector, sentence-transformers, Docker Compose

## Run locally
To be added

## Evaluation
To be added