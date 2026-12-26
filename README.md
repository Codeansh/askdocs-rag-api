# AskDocs

A backend service that answers questions over technical documentation and cites its
sources. It retrieves the most relevant passages with vector search and has an LLM
answer **only** from those passages, returning "Not found in the documents." when
nothing relevant exists.

Indexed corpus: the public [FastAPI documentation](https://github.com/fastapi/fastapi)
(108 markdown files, 1,476 chunks).

## How it works

```
INGEST (offline, run once)
  markdown files → clean → chunk → embed → PostgreSQL (pgvector)

ASK (per request)
  question → embed → top-k nearest chunks → expand with neighbours
           → prompt ("answer only from this context") → LLM → answer + sources
```

## Stack

| Layer | Choice |
|---|---|
| API | FastAPI |
| Vector store | PostgreSQL 16 + pgvector |
| Embeddings | `all-MiniLM-L6-v2` (384 dimensions, runs locally) |
| LLM | `llama3.2` via Ollama (local, no API key) |
| Infra | Docker Compose |

## Running it

```bash
cp .env.example .env            # set a password
docker compose up -d            # Postgres + Ollama
docker exec -it docs-qa-ollama ollama pull llama3.2

git clone --depth 1 https://github.com/fastapi/fastapi.git data/fastapi-src

python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python app/ingest.py            # chunk, embed, store (idempotent)
uvicorn main:app --app-dir app --reload
```

Then `POST /ask` with `{"question": "How do I deploy with Docker?"}`, or use the
interactive docs at `http://127.0.0.1:8000/docs`.

Run the retrieval evaluation with `python app/eval.py`.

## Design decisions

**Corpus selection.** Only `tutorial/`, `advanced/`, `deployment/` and `how-to/` are
indexed. The `reference/` folder is excluded because those pages are mkdocs
placeholders (`::: fastapi.APIRouter`) expanded at build time — they contain almost no
prose, so they produce poor embeddings and answer nothing.

**Markdown cleaning.** The docs contain site-rendering directives that carry no meaning
and only add noise to embeddings: heading anchors (`{ #run-it }`), admonition fences
(`/// tip |`), and HTML tags. These are stripped. Code examples live in separate files
referenced by `{* path *}` include markers; those markers are resolved and the real code
is inlined. Before this, the model had no code to work from and invented FastAPI APIs
that do not exist.

**Chunking.** Paragraph-aware, ~800 characters with 100 characters of overlap. Chunks
are stored with a `chunk_index` so their order within a file is preserved, which the
retrieval step depends on.

**Neighbour expansion.** Embedding similarity measures topical resemblance, not
usefulness. A question phrased in prose matches a prose introduction far better than it
matches the code block that actually answers it — retrieval would return
"HTTP Basic Auth expects a header..." and leave the working example behind. Each
retrieved chunk is therefore widened with the chunk that follows it in the same file
before the prompt is built. This fixed the system's main failure mode.

**Similarity threshold (0.30).** If the best match scores below this, the LLM is never
called and the API returns "Not found in the documents." The value was calibrated from
the evaluation set rather than guessed — see below.

**Deterministic generation.** `temperature: 0` and an instruction to use only the
supplied context.

## Evaluation

18 questions written in plain user phrasing rather than copied from page headings, each
labelled with the file that actually answers it. 16 are in-corpus; 2 are deliberately
out-of-corpus controls that should be rejected.

| Metric | Result |
|---|---|
| hit@k (correct file retrieved) | 15/16 — **94%** |
| top-1 (correct file ranked first) | 11/16 — **69%** |
| False rejections at threshold 0.30 | **0** |
| Out-of-corpus questions correctly rejected | **2/2** |

**Threshold calibration.** The lowest-scoring legitimate question scored 0.340 and the
highest-scoring off-topic question scored 0.253, so the threshold was set to 0.30. An
earlier value of 0.35 silently rejected a valid question. The margin between the two
groups is narrow, which means similarity alone cannot cleanly separate in-corpus from
out-of-corpus questions.

**k makes no difference.** k = 2, 4 and 6 produce identical scores. The additional
chunks retrieved at higher k come from files already in the result set, so retrieval
saturates after the first couple of hits. Raising k costs prompt tokens without
improving coverage.

**Remaining failure.** "How do I close a database session after the request?" retrieves
`advanced-dependencies.md` rather than `dependencies-with-yield.md`.

**Gap between hit@k and top-1.** The right file is usually found but is not always
ranked first — for instance, a question about testing endpoints ranks a link-hub page
above the actual testing tutorial. Reranking would be the natural fix.

## Limitations

- **The generator can corrupt correct context.** The 3B local model paraphrases code
  rather than copying it, and has been observed dropping an import that the retrieved
  chunk contained. Retrieval supplies the right example; the model does not always
  reproduce it faithfully. A larger model, or extracting code blocks from the source
  chunk verbatim instead of letting the model rewrite them, would fix this.
- **~10% of chunks exceed the embedding model's 256-token input limit** (151 of 1,476),
  so the tails of those chunks are not represented in their vectors. The full text is
  still stored and returned. Inlining real code examples is what pushed chunks over the
  limit; splitting long code blocks during chunking would address it.
- **No index on the vector column.** At this corpus size an exact scan is fast enough;
  HNSW or IVFFlat would be needed at larger scale.

## Next

- JWT-protected endpoints and streaming responses
- Return code examples verbatim from the source chunk rather than via the model
- Reranking to close the hit@k / top-1 gap
- Pluggable LLM backend (local Ollama or a hosted API)