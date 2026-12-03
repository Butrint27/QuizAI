# Runtime investigation and verification — 2026-12-03

The port conflict is resolved. QuizAI runs on the originally approved localhost:8000, with Vite on localhost:5173. The existing qwen3.5:2b model is retained: bounded cold loading, a consistent small context and compact sequential generation made real English generation and individual regeneration work. A complete persistent development assessment passed through two students, expiry, deterministic scoring and private results. This is a local development result, not a production-readiness claim.

## Port conflict

The listener was PID 1112, owner butrint, executable Python 3.13 running Uvicorn from the Polymarket_TradingBot checkout. Its application was Seven Crypto DEMO Trading Controls, managed by polymarket-bot.service under systemd. The service was enabled, with Restart=on-failure and a five-second restart delay.

Before termination, its own status reported DEMO mode, running=false, zero positions and no settlement lock. Source inspection confirmed a graceful shutdown handler that stops the controller, persists state and closes resources. The user explicitly authorized targeted termination. A pidfd-verified SIGTERM stopped only that process; systemd reported Result=success, NRestarts=0, inactive/dead. No SIGKILL was needed. Administrator authentication was unavailable to the agent, so the user disabled the specific service locally; subsequent checks confirmed it disabled. No unrelated process or essential service was terminated, and no software was uninstalled.

QuizAI then bound port 8000. Its actual OpenAPI title was verified as QuizAI, rather than accepting any application returning /health. /health, /health/ready, /docs, /redoc and /api/v1/ai/status returned HTTP 200. Real Firefox teacher/student form login and API-backed results confirmed frontend-to-backend cookie/CORS communication. Backend and frontend development servers were deliberately left running for the user; temporary verification Firefox processes were closed.

## Hardware and runtime evidence

| Item | Local observation |
|---|---|
| CPU | Intel Core i5-6300U @ 2.40 GHz; 2 physical cores, 4 logical threads; AVX2/FMA available |
| RAM | 7,828 MiB visible, approximately an 8 GB machine |
| Available before initial benchmark | Approximately 2.8 GiB; memory availability varied with the desktop workload |
| Swap | 8,072 MiB capacity; roughly 4 GiB already used initially; sampled peak approximately 5.05 GiB during the successful benchmark sequence |
| GPU | Intel HD Graphics 520 integrated graphics; no dedicated GPU/VRAM detected |
| Actual acceleration | CPU Haswell backend in runtime logs; /api/ps reported size_vram=0 for the loaded model |
| Disk | Non-rotating SSD, approximately 238.5 GiB physical device; approximately 182 GiB available on the root filesystem at inspection |
| Ollama | Existing version 0.40.19; no relevant service environment overrides were configured |
| Installed model | qwen3.5:2b, 1.88B parameters in runtime metadata, Q8_0, approximately 2.7 GB installed including multimodal components |
| Model allocation | CPU text-model buffer 1,908 MiB; vision-projector worst-case estimate 864 MiB; KV buffer 24 MiB and recurrent buffer 19 MiB at actual context 2,048; compute buffer about 58 MiB |
| Memory pressure | Runner observed in I/O-wait state, rising swap and nonzero memory/I/O pressure averages |
| OOM evidence | No OOM or OOM-kill event in the inspected cgroup counters; no OOM/GPU crash in the supplied journal excerpt |

The cgroup benchmark figures include service memory and page cache, not just runner RSS. Dedicated VRAM is not present on this integrated-GPU machine, and no available dedicated-VRAM figure is claimed. GPU acceleration is not used by the observed runner. No GPU-driver, Vulkan, swap, memory-policy or global Ollama changes were made. The [Ollama hardware documentation](https://docs.ollama.com/gpu) describes acceleration options, but none was assumed to work on this older integrated GPU.

## Established causes and contributing factors

1. **Cold loading exceeded the short test deadline.** The supplied journal shows tensor loading beginning at 06:33:17 and reaching context setup around 06:34:39, about 82 seconds later. CPU warm-up then began. At 06:34:46 the 90-second caller disconnected; Ollama logged cancellation and aborted model loading. This was not a successful generation followed by a client parsing error. Retrying from an unloaded state repeated that cost.
2. **Memory pressure contributed to load latency.** Q8 text weights and a vision projector compete with an active desktop in limited available RAM. The first failed minimal test increased system swap by roughly 0.55 GiB. This supports paging/load pressure, but does not establish an OOM failure. The logs also show fitting against total host RAM rather than just the available desktop headroom.
3. **Changing context can force another cold load.** After successful warm text tests, switching from context 2,048 to 4,096 caused the structured test to hit its 90-second deadline. A separate sequence held context at 2,048 and successfully generated structured questions. The advertised training context of 262,144 was not the allocated runtime context in the observed trace; the actual runtime minimum was 2,048 even when 1,024 was requested.
4. **The application-facing contract needed simplification.** The first application jobs exhausted validation retries despite simpler benchmark JSON succeeding. The model-facing contract previously included database UUIDs and a broad batch schema. It now uses a compact scope_index, an exact requested array size and plain content fields; the backend maps identities and applies the complete internal validation. This change produced and persisted all three real development questions. The exact offending field of the earlier generic validation failures was not retained, so UUID copying alone is not claimed as the sole cause.
5. **Small-model novelty and factual quality need control.** Individual regeneration initially repeated excluded questions. Alternate question forms and clearer exclusion instructions fixed the observed development case. Review also caught an incorrect Entente chronology, ambiguous wording and redundant answer labels; these were corrected through teacher editing before publication. Structural validation is not factual verification.

There was no evidence that PostgreSQL, JWT authentication, scoring, an oversized 262K runtime context or a recorded GPU/OOM crash caused the initial model-loading cancellation. The 2-core CPU also limits sustained throughput, independently of prompt correctness.

## Measured benchmarks

Artifacts are local: [initial bounded attempt](verification/ollama-benchmarks.json), [preload/context-switch sequence](verification/ollama-preload-benchmarks.json), and [consistent 2048 sequence](verification/ollama-context2048-benchmarks.json). Raw model text, timing counters and memory samples are recorded in these files; no academic database writes occurred during benchmarks.

| Test, consistent context 2,048 | Wall time | Prompt evaluation | Generation | Generated tokens | Generation tokens/s | Result |
|---|---:|---:|---:|---:|---:|---|
| Empty-prompt cold preload | 92.794 s | Not reported | Not reported | Not reported | Not applicable | Loaded successfully; 180 s bounded load allowance |
| First warm plain response | 2.085 s | 1.513 s | 0.510 s | 3 | 5.885 | Success |
| Second warm plain response | 0.885 s | 0.443 s | 0.423 s | 3 | 7.094 | Success |
| Simple educational question | 7.542 s | 1.914 s | 5.598 s | 22 | 3.930 | Success |
| Multiple-choice text | 20.441 s | 2.376 s | 18.040 s | 94 | 5.211 | Success |
| One structured question | 32.570 s | 1.883 s | 30.654 s | 166 | 5.415 | One structurally valid question |
| Three structured questions | 74.705 s | 1.859 s | 72.822 s | 380 | 5.218 | Three structurally valid questions |
| Five structured questions | 90.090 s | No final metrics | No final metrics | Not returned | Not available | Timed out; no success claimed |
| Ten structured questions | Not run | — | — | — | — | Skipped after five-question failure |

The separate first successful preload took 95.515 s. These are measured wall times for preload, not invented internal load-duration counters: Ollama did not include those counters in the empty-prompt load response. A single sample is not a statistical reliability benchmark.

The consistent-context sequence sampled peak Ollama cgroup memory around 3.76 GiB; minimum available system memory fell to approximately 0.64 GiB during the five-question case. Loaded-model GPU allocation was zero. Warm one-question generation provided substantially more latency margin than three questions, so the application defaults to sequential batches of one. Five-question calls are not the default, and the timeout is not increased indefinitely to make that case pass.

## Applied changes

- Separate bounded model-loading allowance (180 s) and inference read timeout (180 s), with a five-second connection timeout.
- Stable context 2,048, output limit 1,024, two CPU threads and a 120-second requested idle keep-alive, all configurable in private backend settings.
- Check loaded state and preload before inference rather than combining an expensive first load with the full question prompt. Already loaded models skip preload. Fully saved checkpoints can finalize without contacting AI.
- Compact exact-count wire schema, deterministic server-side scope-ID mapping, option-label normalization, duplicate/content/scope/difficulty/language-declaration validation, and teacher review.
- Successful validated batches and attempt counters persisted in the existing job configuration JSONB, including across failures/restarts; explicit resume only when the draft revision remains unchanged.
- One QuizAI generation worker at a time through a PostgreSQL session advisory lock in AUTOCOMMIT mode. Inference never holds a PostgreSQL transaction. Unrelated Ollama workloads are not stopped or unloaded.
- Genuine persisted-question progress in the UI, bounded batch retries and safe failure codes.
- Lightweight core readiness checks (database identity/query/revision/required tables), with full physical-schema comparison retained in diagnostics/initialization. Database statements have a five-second bound. During Albanian AI work, health/readiness/docs/AI-status and an authenticated class lookup remained HTTP 200; measured durations were 0.019–0.366 s. See [evidence](verification/core-during-inference.json).

## Albanian quality verification

The first [Albanian smoke](verification/ollama-albanian-smoke.json) was structurally valid but actually English despite language=sq, and included an incorrect date. It is marked failed manual language review. A localized prompt and guard against obvious opposite-language stems were added; the [localized retry](verification/ollama-albanian-localized-smoke.json) produced Albanian-like but incoherent/factually unusable content and is marked failed educational review. The guard is limited; it is not language certification. No more expensive Albanian attempts were run and neither output was published. This is an unresolved quality blocker requiring an approved model benchmark and competent language/content review.

## Functional verification

The user explicitly authorized fictional development records. One labelled teacher, two labelled students, a scoped development academic period/A1 assignment, History curriculum and a three-question assessment were created in quizai. A chapter mapping missed in the first review was detected after that run closed. The original run was preserved. A fresh development draft copied its already generated/reviewed content with explicit provenance, verified teacher-only correction to selected WWI/WWII snapshots, and passed the timed workflow again. No fresh inference is claimed for the corrected copy. No unrelated records were deleted or reset. Credentials/state are private in ignored backend/.env.workflow, mode 0600; they are not in reports or screenshots.

[The workflow report](verification/workflow-report.json) records the executed assertions: registration, class/subject assignment, enrollment approval, WWI/WWII topics and completion, real durable generation, individual regeneration preserving other questions, teacher editing/approval and factual corrections, scheduling, pre-opening rejection, identical questions/options, option/question relationship rejection, autosave, refresh/reauthentication restoration with unchanged deadline, one attempt, early submission and answer lock, hidden direct results/exports/summary, deadline rejection, automatic finalization of saved answers, idempotency, Decimal scores 6.67/10 and 3.33/10, released teacher/student history, totals/rankings/CSV and cross-student rejection.

[Real Firefox verification](verification/browser-report.json) used actual form input and cookies against ports 5173/8000. Teacher dashboard/results and one student's private history rendered with API data, and the mobile document had no horizontal overflow. Screenshots: [teacher results](verification/teacher-results.png), [student history](verification/student-history.png), [mobile history](verification/student-history-mobile.png). Browser checks cover login/results; the timed answer/refresh scenario used real HTTP sessions and the actual database, not browser clicks. This distinction is intentional.

## Model decision and alternatives

The installed qwen3.5:2b remains usable for reviewed English preparation, but is not accepted for the complete bilingual goal. Its first Albanian-labelled response was English; a localized retry produced incoherent Albanian-like content. Both failed manual educational review and neither was persisted as a quiz question. At that decision point no replacement had been downloaded. The user then approved Qwen3; its successful installation and subsequent measurements are documented below. No existing model was deleted and no system runtime was reset.

The following registry tags were verified. These were initially **unmeasured alternatives**; Qwen3 measurements after approval appear below. The other two remain unmeasured. RAM ranges are conservative engineering estimates for approximately 2K context, excluding the desktop and allowing runtime overhead; actual memory and English/Albanian quality must be benchmarked after explicit download approval.

| Choice | Exact tag | Registry weights / quantization | Estimated runtime RAM | Expected fit and limitations |
|---|---|---|---|---|
| Best overall alternative | qwen3:1.7b-q4_K_M | 1.4 GB, Q4_K_M; publisher calls it 1.7B, registry metadata reports 2.03B | About 1.8–2.8 GiB | Text-only, lower weight footprint, thinking can be disabled; broad multilingual coverage. Small-model factual errors remain possible. Apache 2.0 |
| Lightweight alternative | qwen2.5:1.5b-instruct-q4_K_M | 986 MB, Q4_K_M, 1.54B | About 1.5–2.5 GiB | Lowest memory demand here, instruction/JSON oriented; less knowledge capacity, Albanian quality unverified. Apache 2.0 |
| Quality-oriented alternative | qwen2.5:3b-instruct-q4_K_M | 1.9 GB, Q4_K_M, 3.09B | About 2.5–3.5 GiB | More parameters, text-only, plausible CPU option if desktop headroom is available; potentially slower and borderline under current memory pressure. Qwen Research license, requiring separate terms review |

Registry sources: [Qwen3 tag](https://ollama.com/library/qwen3:1.7b-q4_K_M), [Qwen2.5 1.5B tag](https://ollama.com/library/qwen2.5:1.5b-instruct-q4_K_M), [Qwen2.5 3B tag](https://ollama.com/library/qwen2.5:3b-instruct-q4_K_M). The [Qwen3 publisher](https://qwenlm.github.io/blog/qwen3/) lists English and Tosk Albanian support; this is not a measured educational-quality result for the quantized candidate. Qwen2.5's registry advertises multilingual and structured-output capabilities, but does not establish Albanian reliability for this project.

If a replacement were desired, I would benchmark qwen3:1.7b-q4_K_M first for the bilingual workload and reduced footprint. I would keep the existing model for the already verified English records and, with approval, benchmark qwen3:1.7b-q4_K_M for the remaining bilingual requirement. Its quality/performance on this machine is still unmeasured. Teacher review remains mandatory regardless of model. Original optional commands (the first was subsequently approved and executed; the other two were not):

```bash
ollama pull qwen3:1.7b-q4_K_M
ollama pull qwen2.5:1.5b-instruct-q4_K_M
ollama pull qwen2.5:3b-instruct-q4_K_M
```

The user subsequently approved downloading qwen3:1.7b-q4_K_M alongside the existing model and benchmarking it. That approval does not establish model quality or change the application default. Download/benchmark results are recorded below. Changing OLLAMA_MODEL needs backend/worker restart, not database migrations, a frontend redesign or scoring/authentication changes.

## Approved Qwen3 follow-up

The user approved the exact Qwen3 candidate download and local English/Albanian benchmarks. The first pull failed partway through with an IPv6 storage-endpoint no-route-to-host error. A resume reused the partial layer and reached all 1,359,279,776 main-weight bytes. The remaining 1,723/11,338/120-byte template/license/parameter layers were fetched over IPv4, verified against the exact registry SHA-256 digests, then uploaded through the documented local blob API. The final native pull succeeded and retained the existing model. This used no system/network configuration changes. Sequential bounded benchmarks follow; download success alone establishes no quality result. No application model default was changed.

### Qwen3 preliminary measurements

The native tag is qwen3:1.7b-q4_K_M, digest prefix 8f68893c685c, 1.4 GB installed. [Sequential benchmark artifact](verification/ollama-qwen3-benchmarks.json). At context 2048/two CPU threads, preload took 8.956 s; warm plain responses took 0.892/0.324 s at 14.130/14.673 generated tokens/s; educational text took 3.422 s, and multiple-choice text 8.644 s. These are individual observations, not a reliability distribution.

The original benchmark schema did not constrain the outer question-array length. On json_1, Qwen3 ignored the prompt's count, generated multiple questions, and hit its 304-token output cap after 35.908 s (9.008 tokens/s). HTTP succeeded, done_reason=length; JSON was truncated and rejected. Three/five/ten were skipped. This is a real failed benchmark, not evidence that valid application generation is impossible. The application has an exact-count schema and a separately configured 1024-token budget; that path is checked separately without changing the default model.

At the failed JSON case, sampled service cgroup memory peaked at 2.44 billion bytes, minimum available RAM was 1.79 billion bytes, and GPU allocation remained zero. The loaded model reported about 1.65 billion bytes. Service cgroup includes cache; these are not pure process RSS. Faster text and lower memory do not establish Albanian or factual suitability.

The [actual application English smoke](verification/qwen3-english-application-smoke.json) succeeded at exact count one in 34.023 s, using the application schema/output cap and the stored development scope read without academic writes. The question and explanation were coherent and passed basic factual review (the Sarajevo assassination as an immediate WWI trigger). This does not certify broad quality or multi-batch reliability.

The [actual application Albanian smoke](verification/qwen3-albanian-application-smoke.json) returned structurally valid JSON in 60.359 s, but failed educational review: the stem was incoherent, options were invented, and the explanation repeated generation instructions. The artifact preserves the raw question and explicitly records the manual failure; no quiz/question write occurred. No retry is claimed and no further candidate was downloaded. Qwen3 therefore improves the measured CPU/memory behavior but does **not** resolve the bilingual quality blocker. The default remains qwen3.5:2b, with teacher review mandatory for its verified English path. Neither tested small model is accepted for autonomous Albanian question preparation. The other candidates remain estimates; a larger model would need tighter RAM planning and separate approval/testing, and no guarantee of Albanian quality is made.

Final checks after implementation: 117 backend unit tests and 3 opt-in read-only integration tests passed; 11 frontend tests across 7 files, Oxlint/type checking/production build and Ruff passed. OpenAPI was regenerated. Source/report credential scanning passed; private environment/state files are ignored and mode 0600. Core readiness returned 200 during the Qwen3 Albanian request. No schema migration was required for this runtime iteration. The application/API development servers were restored on 5173/8000 after final availability checks.

Blob-transfer method reference: [Ollama API documentation, create/check blob](https://github.com/ollama/ollama/blob/main/docs/api.md). Only verified registry metadata bytes were uploaded locally; no academic payloads or machine diagnostics were sent to the model registry.
