# Local AI generation

The existing Ollama installation is unchanged. The current configured model remains qwen3.5:2b at localhost:11434. The [runtime investigation](runtime-investigation.md) records measured hardware, cold/warm timings, structured benchmarks, actual validation failures and the alternatives researched and the subsequently approved Qwen3 download/benchmark. The configured application default is unchanged.

## Configuration and transport

All model/runtime choices are typed backend/.env settings: OLLAMA_BASE_URL, OLLAMA_MODEL, OLLAMA_LOAD_TIMEOUT_SECONDS, OLLAMA_TIMEOUT_SECONDS, OLLAMA_CONNECT_TIMEOUT_SECONDS, OLLAMA_CONTEXT_SIZE, OLLAMA_OUTPUT_TOKEN_LIMIT, OLLAMA_BATCH_SIZE, OLLAMA_RETRY_LIMIT, OLLAMA_NUM_THREADS, OLLAMA_KEEP_ALIVE_SECONDS and OLLAMA_THINK. The current measured configuration uses a 2,048 context, one question per batch, 1,024 output-token cap, two CPU threads, 120-second keep-alive, three bounded retries and separate 180-second cold-load/inference budgets. Retries and budgets have finite validation bounds.

The HTTPX client uses [Ollama's generation API](https://docs.ollama.com/api/generate). It checks loaded state and performs an empty-prompt preload when needed, outside a database transaction. This separates the observed 93–96 second cold load from actual prompt generation. Existing loaded models skip preload. Thinking is disabled only for models whose advertised capabilities support that parameter. No global Ollama flags, GPU drivers, swap settings or other applications' model state are changed.

## Compact contract and validation

The model receives a small exact-count schema containing scope_index, text, four options, one integer correct index, explanation, difficulty and language. It never needs to invent or copy database UUIDs. Scope indexes are mapped deterministically to the selected snapshot on the server. Field/count bounds, normalized duplicate questions/options, supported difficulty, matching declared language and curriculum identities are validated independently. Redundant A–D option labels are removed before uniqueness checks. Model text and errors do not become logs containing credentials or configuration.

The prompts include exclusions and varied question forms to reduce repetition. Albanian requests use localized instructions. A deterministic stem guard rejects clearly English questions in an Albanian request and vice versa; it is deliberately described as a limited guard, not full language detection or certification. Neither a correct scope_index nor a language label proves semantic curriculum fidelity, actual language quality or factual accuracy.

Teacher review remains mandatory. Teachers can edit content/options/explanations, select another already chosen curriculum snapshot on an unpublished draft, and approve. Reassignment to unselected curriculum is rejected. Published content and snapshots stay immutable. The development review corrected chronology, wording and a curriculum mapping rather than silently changing a published assessment.

## Durable jobs and partial recovery

Each job snapshots its model, curriculum, requested count and draft revision. The existing configuration JSONB stores validated question batches, the current batch attempt count and safe error codes; no schema migration was needed. SKIP LOCKED claiming and leases recover abandoned work. Every checkpoint verifies job owner and quiz revision. A session advisory lock in AUTOCOMMIT mode allows one QuizAI inference worker at a time without holding a transaction during inference.

Successful batches survive later failures. A failed batch retries at most the configured limit; an explicit teacher resume resets the failed batch's attempt counter only when the draft is unchanged and preserves saved questions. Recovering a fully saved checkpoint does not require contacting Ollama. Final question insertion/replacement is transactional and scoped to the editable quiz/target question. Late work cannot overwrite a published, cancelled or revised draft. Individual regeneration leaves other questions untouched and resets target approval.

The teacher UI displays actual persisted counts, not invented progress. /api/v1/ai/jobs/{id}/retry is the explicit resume operation. Auth, curriculum, published attempts, answer saving, timing, finalization, scoring, results and core readiness do not call inference. Full-schema checks remain in diagnostics instead of running on every readiness request.

## Actual model assessment

English independent benchmarks: one valid structured question in 32.570 seconds; three in 74.705 seconds; five exceeded 90 seconds, so ten was not run. The real English development job persisted three questions through single-question checkpoints. Individual regeneration initially failed duplicate checks, then passed with the improved novelty instructions. The real teacher/student workflow and private results passed.

Albanian is **not educationally accepted** on the current model. The first smoke response was English despite language=sq; the localized retry produced Albanian-like but incoherent/factually unusable content. Both responses were kept as diagnostic artifacts, and neither was inserted as an assessment question. The initial structural-pass status was explicitly annotated as a failed manual language/quality review. A native-speaker review and stronger model benchmark remain necessary. No replacement is assumed to solve this without testing.

Run the generation worker from backend with the existing virtual environment:

```bash
python -m app.workers.generation
```

No paid/cloud model, fallback question bank, RAG, document ingestion, automatic publication or AI grading is introduced.

Approved Qwen3 follow-up: the candidate was installed alongside qwen3.5:2b after explicit approval. Its preload was 8.956 s and its exact-schema English smoke passed in 34.023 s. The Albanian smoke was structurally valid in 60.359 s but failed educational review (incoherent content and copied instructions). No generated diagnostic question was persisted, no default model was changed, and the bilingual quality blocker remains. See [the runtime report](runtime-investigation.md#approved-qwen3-follow-up).
