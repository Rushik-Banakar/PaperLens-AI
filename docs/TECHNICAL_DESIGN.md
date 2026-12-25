# PaperLens AI — Technical Design Document (TDD)

**Version:** 1.1 | **Date:** 15 December 2026 | **Status:** Approved design baseline (v1.1) — Phase 01 POCs pending before HLD/LLD  
**Parents:** `docs/PRD.md` v1.1; `docs/FRD.md` v1.1; `docs/DECISION_LOG.md`  
**Scope:** M01–M14; M15 deferred. No implementation authorized by this document alone.

## 1. Design objectives
Build an interactive, faithful article reader with low-latency concept exploration, evidence-grounded assistance and incremental agentic learning. Preserve all FRD acceptance criteria. Optimize for single-developer, Windows-compatible local development and controlled portfolio demonstrations. Paid API expenditure must remain zero; no commercial capacity or quota entitlement is assumed. Prefer deterministic processing over agent calls when possible. Every output must have provenance, ownership and version metadata.

## 2. Architecture and component boundaries
Use a modular monolith: Next.js/TypeScript client, slim FastAPI modular API, separate PostgreSQL-backed ingestion/cleanup worker process (`SELECT ... FOR UPDATE SKIP LOCKED`), PostgreSQL/pgvector, and private file storage. Run locally with Docker Compose (4 core V1 containers: `web`, `api`, `worker`, `postgres`, plus optional `--network=none` math/parser sandbox or `ollama`; Linux containers via WSL2 on Windows, subject to hardware validation). Defer Redis/Valkey and Celery until multi-instance scaling proves necessary; PostgreSQL `pg_advisory_lock` and indexed tables serve V1 single-flight locking and durable caching. V1 uses self-contained FastAPI + PostgreSQL JWT/HTTP-only cookie authentication abstracted behind an `AuthProvider` interface; no trust in client-supplied owner IDs.

```mermaid
flowchart TD
  U[Browser / Next.js] --> A[FastAPI API + AuthProvider]
  A --> D[(PostgreSQL / pgvector + SKIP LOCKED Queue)]
  D --> W[Isolated Ingestion / Cleanup Worker]
  A --> S[Private Document Storage]
  W --> S
  A --> G[AI Gateway / V1 Direct Services / V2-V3 LangGraph]
  G --> L[Local ONNX Embeddings / Reranker]
  G --> P[Allowlisted Free LLM Providers]
  G --> E[Approved Academic Sources]
```

Frontend owns navigation, article rendering, selection, accessibility and streaming UI. API owns authorization, validation, domain services, state transitions and evidence contracts (without loading heavy PDF layout models). Workers own bounded durable processing; DB is authoritative for job status, leases and locks. Gateway owns model capabilities, quotas, consent, retries and structured outputs. No direct browser access to model keys or private filesystem paths. External search is a controlled server-side tool.

## 3. Proposed stack and validation gates
| Layer | Candidate | Validation before pinning |
|---|---|---|
| UI | Next.js, React, TypeScript, Tailwind, shadcn/ui | Keyboard/touch reader and responsive article prototype |
| Rendering | Structured React blocks, sanitized Markdown, KaTeX, PDF.js | Stable text spans, formula rendering, original page jump |
| API | Python 3.11 (host-verified 3.11.0) / 3.12 Docker alignment, FastAPI, Pydantic, SQLAlchemy, Alembic | Compatible dependency lock, slim API dependencies and migrations |
| Parsing | Docling (MIT) vs permissive parsers (`pypdfium2` / `pdfplumber`) benchmarked in POC-01; restrict PyMuPDF (AGPLv3) unless AGPLv3 is accepted | Two-column order, provenance, region crops, CPU/RAM and distribution license verification |
| Retrieval | Local ONNX Runtime (`fastembed`), 512-token model candidate (`BAAI/bge-small-en-v1.5`, 384-dim), pgvector, PostgreSQL FTS (`tsvector`), local MiniLM cross-encoder | Benchmark retrieval (`Recall@5 >= 85%`), chunk truncation and CPU RAM |
| AI | Direct Python adapters + Pydantic in V1; LangGraph in V2–V3 multi-step workflows | Free account capabilities, structured output and streaming smoke tests |
| Queue/cache | PostgreSQL `SKIP LOCKED` + `pg_advisory_lock` + durable cache tables in V1 (Redis/Valkey & Celery deferred) | Crash recovery, lease/heartbeat, idempotency and single-flight lock behavior |
| Auth/storage | Self-contained FastAPI + PostgreSQL JWT/HTTP-only cookies (`AuthProvider` interface); private local volume | Argon2id hashing, CSRF protection, rate limits and secure deletion |
| Math/graph | SymPy, NumPy, React Flow | AST-whitelisted math operations in isolated no-network/no-FS sandbox; zero arbitrary `eval`/`exec` |
| Testing | Pytest, Vitest, Playwright | Reproducible offline suite, opt-in live tests |
| Ops | Docker Compose (4 core V1 containers), GitHub Actions, structured local `usage_ledger` logs; LangSmith disabled by default | Local startup, secret redaction, free quota/retention review |

Pin exact package versions after compatibility spike, commit lockfiles, and record licenses. No provider model ID is approved until actual account eligibility is established. Antigravity coding model and application runtime models are separate.

## 4. Repository organization
```
PaperLens-AI/
  apps/web/                  # Next.js client
  backend/
    app/
      api/                  # versioned routes and dependencies
      core/                 # settings, auth, errors, logging
      modules/              # workspace, papers, reader, concepts, rag, summaries
                            # math, multimodal, discovery, comparison, learning,
                            # assessments, implementation (later releases)
      ai/                   # gateway, prompts, schemas, retrieval, graphs, tools
      infrastructure/       # DB, storage, cache, queue, external clients
      workers/              # ingestion, cleanup (no V1 precompute worker)
    migrations/
    tests/
  tests/e2e/
  evals/                    # fixtures, annotations, runners, results
  infra/                    # compose and container definitions
  docs/                     # PRD, FRD, TDD, architecture, decisions, APIs
  .env.example
  AGENTS.md
  README.md
```
One-way dependencies: routes -> domain services -> interfaces/adapters. Modules exchange typed DTOs, not private tables directly. Avoid cross-module imports of UI or persistence internals. No empty future services required in V1.

## 5. Logical data architecture
Use UUIDs, UTC timestamps, explicit owner_id, version IDs, foreign keys, uniqueness constraints and migrations. All private queries scope owner and active status. Composite ownership FKs or equivalent transactional checks prevent cross-owner associations; test row-level security if adopted, and never rely solely on it. Storage keys opaque, generated by server; no public bucket. Detailed ERD deferred.

| Entity | Key design |
|---|---|
| users / profiles / consents | auth subject unique (local Argon2id credentials); proficiency, external processing consent, memory opt-in |
| papers / paper_versions | owner, content SHA-256, canonical arXiv ID + version, parser version, source URL, status; owner-scoped duplicate/update identity |
| sections / blocks / assets | stable IDs per version, ordering, page, bounding box, normalized text, asset crop key |
| chunks / embeddings | block references, page/span provenance, index generation, embedding model and dimension |
| concepts / occurrences | canonical term plus contextual sense, exact Unicode code-point offsets, extraction version |
| explanations | owner, paper version, span/context hash, depth, evidence IDs, generator version, status (no `source_mode`) |
| conversations / messages / citations | scope, role, status (`complete`/`abstained`/`incomplete`/`failed`/`canceled`), verified evidence references, timestamps |
| notes / bookmarks / reading_progress | owner, nullable paper version (supports detached notes), note type, block anchor, explanation metadata |
| jobs / attempts | owner, target version, stage, status, lease/fencing token, idempotency key, retry/error metadata |
| feedback_reports | owner, target type (highlight/explanation/grade), target ID, reason, timestamp |
| learning_nodes / edges / mastery | owner ID (over curated public seed), concept ID, typed edge, provenance, unified mastery/staleness, opt-in (V3) |
| assessments / reviews | question, rubric, response, feedback, SM-2 due date (V3) |
| usage_ledger | correlation ID, owner/system bucket, provider, model, tokens, latency, outcome; no raw private prompts |

Store original extracted content separately from generated paraphrases. Version embeddings and rebuild in staging before activating; never mix incompatible vector dimensions. Evidence citations resolve only to current authorized versions or explicitly retained authorized historical sources. Deletion tombstone blocks every access and late job write; cleanup removes dependent data, checkpoints and caches.

## 6. Document intelligence — M02/M03 (FR-02-001–008, FR-03-001–007)
1. Authorize upload, stream to bounded temporary file, validate PDF signature/structure, enforce V1 caps `25 MB / 50 pages` (`FR-02-001`), detect encrypted/corrupt/scanned or garbled-font (`ToUnicode` CMap printable-ratio gate per `FR-02-008`) PDFs, and reject or expose safe original as partial/unsupported. Do not trust MIME or filenames. Import only approved public arXiv URLs; validate every redirect, DNS/IP and response size, deny private/link-local/loopback destinations and arbitrary schemes.
2. Hash bytes and canonical arXiv ID; deduplicate within owner while permitting explicit new-version updates (e.g., arXiv `v1 -> v2` per `FR-02-002`). Store private original and transactionally insert a `jobs` row (`SKIP LOCKED`). Worker consumes idempotently; acquire lease, confirm active owner/version state.
3. Parse with benchmarked V1 parser selected via `POC-01`; preserve headings, paragraphs, reading order, captions, assets, page references and bounding boxes. Always capture bounding-box page-region PNG crops (150–200 DPI) for detected figures, tables (including split tables) and unparsed/fallback equations so vector diagrams (`TikZ`) are preserved. Treat parser input as hostile; sandbox with CPU, memory, time and `--network=none` / OS isolation. Missing equations/assets marked partial; link original crop/PDF, never invent values.
4. Normalize text (NFC Unicode, ligature expansion, line-break de-hyphenation) deterministically once into `ArticleBlock` JSON: `block_id`, `section_id`, `order`, `type`, `normalized_text`, `page`, `source_bbox`, `asset_id`, `extraction_status`. Version normalization algorithm; anchor `M04` spans and `M03` annotations to `normalized_text` using Unicode code points (frontend converts UTF-16 indices explicitly).
5. Chunk section-aware blocks (`350–500` tokens, overlap `50–70`, keeping tables and captions as atomic units) sized within the 512-token local embedding limit (`BAAI/bge-small-en-v1.5`, 384-dim via ONNX/`fastembed`). Do not cross unrelated sections; preserve captions and identifiers. Embed locally in batches; publish staged active version atomically. Partial status still permits reading/RAG over extracted sections while flagging incomplete pages.
6. Extract base technical-term occurrences deterministically (`FR-04-001`) with zero external LLM calls so `Enhanced` reading never waits for AI or fails on quota exhaustion. No eager `M04` LLM prewarming in V1 ingestion (`DEC-003`). Progress stages: validate, parse, normalize, crop, index, term-anchor. Status: `queued`/`processing`/`ready`/`partial`/`failed`/`canceled`. Retry permitted from `failed` or `partial`.

Reader renders typed React blocks from `normalized_text` rather than trusting model HTML. `Enhanced` mode adds deterministic/validated term spans and rendered assets without LLM rewriting; `Original` mode preserves extracted text; `Simplified` mode generates lazy per-section AI paraphrases on demand (`FR-03-002`). Original PDF is served via authenticated endpoint (`PDF.js` with scripting disabled). Maintain 3-pane responsive layout, TOC, source page jumps, reading progress (`FR-01-002`), `Original`-anchored annotations, and V1 `My Notes` CRUD (`FR-03-007`). Sanitize markup, enforce KaTeX `trust: false`, restrict external assets.

## 7. Signature concept intelligence — M04 (FR-04-001–008)
Extract term candidates using a hybrid deterministic-first pipeline: curated AI/ML glossary + longest-match phrase/acronym span matcher on `normalized_text` (guaranteed valid code-point offsets, 100% functional at quota zero), plus optional bounded context disambiguation when consented and quota permits. Resolve overlaps deterministically (longest valid span with priority tie-break). Highlight only verified spans; keyboard and click/touch accessible.

Split hover triggers (`FR-04-002`, `DEC-003`): cached preview opens at `~200 ms` hover intent (canceling timer if pointer exits); **uncached** LLM generation triggers only on click, `Enter`, or explicit sustained dwell (`>=500 ms`) with client debounce to prevent request storms. Do not close interactive popup when pointer enters it; `Escape`/outside click dismisses and restores focus. Client deduplicates via `AbortController` and ignores stale responses. Server resolves authorized occurrence or bounded selection; user-supplied context cannot override ownership.

Explanation schema (kept compact to minimize repair calls on small free models): `term`, `depth`, `simple_definition`, `role_in_paper`, `illustrative_example`, `prerequisites[{term, reason}]`, `evidence_ids`, `uncertainty`, `generation_version`. Paper claims cite valid evidence; non-paper prerequisite roles omitted cleanly rather than fabricated. Validate against Pydantic schema; allow at most one bounded repair within request budget.

Cache key: `(owner_id, paper_version_id, span_or_context_hash, depth, generation_version[, personalization_version in V3])` (`source_mode` removed per `DEC-003`). Store strictly in `owner_id`-isolated PostgreSQL table (`explanations`); invalidate on version change or deletion. Lookup DB cache before model invocation; coordinate concurrent misses via PostgreSQL `pg_advisory_lock` + transactional `in_progress` row state (singleflight without Redis). Never cache failed responses. Strictly on-demand generation in V1 (`P0`); optional `P1` warm-up only if consented and surplus quota exists. Nested exploration max depth `5` (`FR-04-005`), cycle detection on visited concept IDs, breadcrumb/back navigation. Do not interpret hover/click as mastery.

## 8. Advanced RAG — M05/M06 (FR-05, FR-06)
Request scope: authenticated owner, selected paper version(s), optional section/bounded selection, user question, source mode (`paper-only` vs `paper-plus-trusted-sources`) and thread ID. In V1 trusted-sources mode, external retrieval is strictly limited to other papers in the owner's library plus bounded `arXiv`/`OpenAlex` abstract lookup (`DEC-004`), consent- and policy-gated. Academic metadata/abstracts are labeled separately as external evidence, never full-text proof.

Pipeline:
- Normalize query; resolve follow-up using bounded PostgreSQL `messages` window only when necessary.
- Retrieve dense top 20 (exact filtered `pgvector` cosine scan scoped by `owner_id` + `paper_version_id` for V1 single-paper 100% recall; benchmark approximate HNSW only for V2/V3 multi-paper scale) and lexical top 20 (`tsvector` FTS); merge via Reciprocal Rank Fusion, rerank top 12–20 locally via lightweight ONNX cross-encoder (bypass gracefully if CPU latency exceeds budget), select top 5–8 within prompt budget.
- Allow at most **1** V1 query rewrite (`FR-05-006`) only when initial retrieval score/coverage is below threshold (reserving up to 3 refinements for V2–V3 agent workflows).
- Stream answer (`delta` SSE events) embedding inline `[C#]` chunk tags mapped to retrieved blocks. Run a **deterministic zero-LLM server-side citation validator** on completion confirming every `[C#]` exists in authorized retrieved scope (`FR-05-004`), resolving exact anchors in the authoritative `final` SSE event and stripping/flagging unverified tags (eliminating post-stream paragraph deletion flicker and extra LLM judge calls). Abstain cleanly when evidence is insufficient (`abstained` status).
- Persist complete/abstained/incomplete messages and citation maps; interrupted streams marked incomplete, retry safe without duplicate final turns.

Summaries (`M06`): generated **lazily on demand** when Summary tab or section summary is requested (`FR-06-001`, `FR-06-002`), using bounded map-reduce chunks (`<=3,500–4,000` input tokens/call) so 50-page papers stay within free TPM caps; cache per paper version, mark missing fields `not_reported`, never fabricate numerical metrics. Original claims remain accessible.

## 9. Application model gateway and zero-paid-API policy (FR-X-004/006/010)
Define task types: extraction, short explanation, grounded generation, structured output, tool calling, vision. Registry entries include provider/model, verified free eligibility, supported capabilities, context/output limits, consent classification, enabled flag and quota configuration. Candidate remote providers Gemini and Groq; optional Ollama only after hardware test. Local embeddings/reranking avoid paid embedding services. No automatic billing, paid-tier fallback or quota circumvention. Operator must verify account free status and provider terms before enabling; credentials alone do not prove free availability. Disable unknown entitlement. Never hard-code daily quotas or assume Antigravity quota transfers to app APIs.

Use centralized token estimate (`~3.5 chars/token` + vision image-token allowance) and atomic quota reservation (`usage_ledger`); reconcile against provider response headers/usage. Respect provider headers/`retry-after`; minute exhaustion retries only within request deadline and total budget; daily exhaustion opens circuit until provider reset or manual verification. Retry transient failures at most once or twice per provider within total deadline; no retries for auth/config/invalid requests or exhausted daily caps. At most one compatible fallback; target **1** remote LLM call per normal hover miss (compact schema, fail-fast **8–10s** timeout) and max **4–6** calls for multi-step V2–V3 agent requests (interactive chat deadline **60s**). Gate all background LLM work behind explicit `FR-X-006` consent; declining consent disables cloud AI while preserving local reading, `My Notes` and local search (`Ollama` optional after hardware check). Log correlation ID, provider, model, tokens, latency and error category only; redact secrets and raw private content.

## 10. LangGraph architecture and advanced modules
V1 (`M04`–`M06`): direct async Python services only (zero LangGraph supervisor or checkpoint overhead). V2–V3: introduce **LangGraph** selectively for stateful multi-step workflows (`M09`, `M10`, `M14`) with deterministic UI-action routing and conditional subgraph dispatch only when warranted. Tool calls allowed only by scoped server-side registry. State includes `request_id`, `owner_id` (server assigned), authorized scope, intent, evidence IDs, bounded messages, tool outputs, step count, deadline, token/call budgets, errors and final status. Derive short-term thread memory directly from PostgreSQL `conversations`/`messages` rather than duplicating chat state in external checkpoints (guaranteeing atomic `FR-X-008` deletion). Never let model change authorization or budgets.

| Module / FR family | Technical design and failure behavior |
|---|---|
| M07 / FR-07 | Equation crop/LaTeX (with optional `M08` vision-to-LaTeX fallback); typed symbol schema; AST-whitelisted SymPy/bounded NumPy inside `--network=none` / OS-isolated process with strict CPU/RAM/timeout; zero `eval`/`exec` of generated code |
| M08 / FR-08 | Lazy on-demand page-region crop plus caption/context to verified consented vision model; cache per `owner_id`; distinguish observed labels/values from inference; unreadable or unavailable/unconsented model -> caption-only notice + original crop |
| M09 / FR-09 | Shared academic search adapter for `arXiv` (`<=1 req/3s` single connection), `OpenAlex`/`Crossref` polite pools and `Semantic Scholar` (with free key); pagination, cache, dedupe by DOI/arXiv ID; no paywall bypass; explicit import |
| M10 / FR-10 | Retrieve/synthesize per selected paper (`2–5` papers) using cached `M06` breakdowns + targeted retrieval; DB retrieval concurrent, remote LLM calls paced via provider semaphore (`<=1–2` concurrent) to avoid RPM bursts; flag incomparable benchmarks |
| M11 / FR-11 | Curated public AI/ML seed taxonomy + `owner_id`-isolated private concept nodes/edges with evidence and confidence; PostgreSQL adjacency list, bounded neighborhood traversal with cycle detection; React Flow; no invented prerequisites |
| M12 / FR-12 | Single source of truth mastery core mapping `{unknown, learning, understood}` + confidence + staleness cutoff (`30d`) to `{beginner, intermediate, advanced}`; updated solely by explicit user action or validated `M13` assessments; block ingestion/tool writes |
| M13 / FR-13 | Evidence-grounded notes (building on V1 `My Notes`), deterministic MCQ/cloze grading, rubric-scored open-ended feedback, deterministic SM-2 spaced repetition, sanitized Markdown export with readable citations |
| M14 / FR-14 | Implementation subgraph derives steps/pseudocode/PyTorch examples with paper links; static syntax check via non-executing `ast.parse()`; verify official repo via paper links + GitHub Search API with README size/injection guards; labeled unexecuted |
| M15 / FR-15 | Deferred: reuse scoped Q&A through speech adapters; local Faster Whisper/Piper candidates subject to hardware/license; explicit mic consent, interruption, no raw audio retention by default |

Supervisor is not a mandatory extra LLM call; deterministic route for explicit UI actions, classify only ambiguous chat. Concept tutor, research, math/visual, learning coach, implementation subgraphs added only when measurable benefit. Parallelism for independent evidence collection, not unrestricted agents. Bound graph steps, tools, tokens and wall time; stop on exhausted budget, cancellation or verified answer. Human confirmation for persistent mastery or user-facing changes. All tools treat retrieved instructions as data.

## 11. API and frontend contracts (preliminary)
Version prefix `/api/v1`; JSON Pydantic models and generated OpenAPI. Self-contained JWT/HTTP-only cookie authentication (`HttpOnly; SameSite=Lax`, Argon2id passwords, CSRF token/Origin validation, refresh revocation, `/auth/*` rate limiting) behind an `AuthProvider` interface. Consistent errors: `code`, `safe_message`, `request_id` (correlation ID), `retryable`, optional `retry_after`. `401` unauthenticated, `404` for unauthorized/private IDs, `422` validation, `409` conflict, `429` quota/rate limit, `503` unavailable. Never leak internal exception or document contents.

| Method and path | Purpose |
|---|---|
| POST /auth/register, /auth/login, /auth/logout, /auth/refresh | Self-contained auth flow with login throttling and CSRF protection |
| GET/PATCH/DELETE /me | Profile, proficiency, consent, and full account deletion (`FR-X-008`) |
| GET /ops/quotas | Redacted developer/operator quota, token and active model telemetry (`FR-X-011`) |
| GET/POST /papers | Library / upload (multipart, `25 MB / 50 pages`), idempotency key |
| POST /papers/import | Validated arXiv URL (supports duplicate notice or explicit `v1 -> v2` update) |
| GET/DELETE /papers/{id} | Metadata/status / logical delete (`?delete_notes=false&delete_memory=false`) |
| GET /papers/{id}/article | Versioned ordered blocks (`normalized_text`), pagination if needed |
| GET /papers/{id}/pdf; GET /papers/{id}/assets/{asset_id} | Authorized original PDF & page-region crops (`nosniff`, never public) |
| GET /jobs/{id}; POST /jobs/{id}/retry or /cancel | Processing status/control |
| GET /papers/{id}/concepts | Verified deterministic/enriched occurrences by section |
| POST /explanations | Occurrence/selection, depth; cached or on-demand response (no `source_mode`) |
| POST /feedback | Report inaccurate highlight, explanation or grading (`FR-04-008`) |
| POST /conversations; GET /conversations/{id}/messages | Thread and history (delete thread supported) |
| POST /conversations/{id}/messages | Create message, SSE stream (supports `paper-only` / V1 trusted sources) |
| POST /messages/{id}/cancel | Cancel generation |
| GET/POST /papers/{id}/summary; /sections/{sid}/summary; /sections/{sid}/simplified | Lazy on-demand breakdown, section summary, and labeled `Simplified` paraphrase |
| GET/POST /notes; PATCH/DELETE /notes/{id} | V1 `My Notes` CRUD (saved `M04` notes & reader notes; detached-safe) |
| PUT /papers/{id}/progress | Reading position and section progress ratio |

Detailed OpenAPI schemas, auth flows, version conflict rules, pagination and future endpoints belong in API specification. SSE events: `status`, `delta`, `citation`, `final`, `error`, `canceled`; include monotonic sequence and request/message IDs. Client uses `AbortController`, stale-response guards, query caching and accessible status updates. Hide unimplemented V2/V3 navigation routes in V1 (`FR-01-002`). No secrets in public frontend env. Sanitize all content. Reader desktop three-pane layout, responsive drawers/mobile tap; no requirement for exact mockup pixels until UX design.

## 12. Async processing and lifecycle
Dedicated Python ingestion/cleanup worker process separate from API, polling PostgreSQL `jobs` via `SELECT ... FOR UPDATE SKIP LOCKED` (no Celery/Redis broker or separate outbox dispatcher in V1; `ADR-001`). Idempotency keys scoped by owner and operation; use unique DB constraints and transactional state transitions. At-least-once delivery assumed; tasks validate active version and fencing token before commit. Use leases/heartbeat, bounded timeout and retry; stage outputs under attempt ID, clean abandoned artifacts, publish only successful generation. Single-flight `M04` locking uses PostgreSQL `pg_advisory_lock` + transactional row status. Cancellation marks durable state, cooperative stop; discard late results. Job status via polling in V1; SSE optional. Paper deletion immediately tombstones, revokes authorization and enqueues cleanup across files, vectors, region crops, chats, annotations and private `M04` caches while keeping `notes` and `M12` mastery detached (`paper_version_id = NULL`) by default unless cascade deletion is opted in (`DEC-006`). Account deletion removes everything. Proposed physical deletion target `24h` under healthy worker; local volume backups `0 days` unless automated backups are configured (`30 days` cap if enabled). Restore must reapply tombstones. No indefinite retention hidden from user.

## 13. Security, privacy and threat model (FR-X)
- Tenant isolation: derive identity from verified auth session/token, scope every repository query, join, cache, vector search, asset download, job and graph node/edge by `owner_id`; test guessed IDs and cross-tenant filters.
- File & math sandboxing: stream limits (`25 MB / 50 pages`), isolated parser subprocess/container (`--network=none` + CPU/memory/timeout), `M07` AST-whitelisted SymPy/NumPy evaluator (zero `eval`/`exec`/`import`), no execution of embedded PDF JS/attachments, safe filenames; serve PDF/crops via authorized API only with `X-Content-Type-Options: nosniff`.
- SSRF: strict scheme/host allowlist for `arXiv` (and `OpenAlex`/`Semantic Scholar`/`GitHub` where enabled), `follow_redirects=False` with manual hop validation, resolve DNS before connect and deny RFC1918/loopback/link-local/IPv6-ULA ranges on every hop, bounded streaming download.
- Prompt injection: separate untrusted PDF/repo evidence from instructions inside delimited schemas, tool permissions enforced server-side, never allow `M02`/`M14` inputs to mutate `M12` memory directly. Check output links and `[C#]` citations.
- Web security: CORS explicit origins, CSRF protection on cookie-auth mutating routes, per-user/IP rate limits on auth/upload/AI routes, restrictive CSP, Markdown `rehype-sanitize` (no raw HTML), KaTeX `trust: false` + `maxExpand`, PDF.js `isEvalSupported: false` + scripting disabled, parameterized SQL, dependency/license scans.
- Consent: local-only processing mode (`FR-X-006`); cloud inference and tracing require explicit consent, do not transmit unpublished papers or trigger background LLM tasks without consent. No raw content logs; redact secrets and PII. User can inspect/delete learning memory. Respect source licenses, no unauthorized redistribution.
- Secrets: server environment/secret store, gitignore `.env`, `.env.example` placeholders, rotate leaked credentials; never ask coding agent to print keys. Runtime free-tier config must be fail-closed.

## 14. Performance, observability and deployment
Local Docker Compose services: `web`, `api` (slim, no heavy PDF parser weights), `worker` (`SKIP LOCKED` ingestion/cleanup), and `postgres` (`pgvector` + `tsvector`), plus optional `--network=none` sandbox / `ollama`. Private mounted volumes, health checks, migrations as controlled job, non-root containers where feasible. Bind local demo ports to loopback; hosted deployment is separate review with TLS, backups and quota/cost check. Start with one worker and concurrency 1, tune CPU-bound parser/embedding batch size after `POC-01`/`POC-02`. Use pagination, bounded context, lazy cached summaries/`Simplified` views, single-flight Postgres hover, no repeated supervisor calls. Track correlation ID, stage latency, cache hit rate, queue age, failure categories, token totals and quota exhaustion in local `usage_ledger` (surfaced redacted via `GET /ops/quotas`); LangSmith disabled by default. No claim of zero infrastructure cost at scale.

## 15. Testing and evaluation
| Test layer | Scope |
|---|---|
| Unit | span matching, Unicode code-point/UTF-16 offsets, cache keys, schema validation, routing, quota, `[C#]` citation validator, `M07` AST whitelist, state transitions |
| Integration | PostgreSQL/pgvector exact/filtered owner queries, JWT/CSRF/rate-limit, `SKIP LOCKED` worker, `pg_advisory_lock` single-flight, storage cleanup & detached notes, provider stubs, SSRF and prompt injection fixtures |
| E2E | FRD `E2E-01`–`E2E-15` per release (including consent-declined local-only `E2E-13`, hover-storm/keyboard/XSS `E2E-14`, duplicate/garbled-font/cancel/M08 fallback/M14 repo injection `E2E-15`) |
| AI eval | Two-tier: (1) Automated Offline CI Gate (reading-order score, provenance, `[C#]` validity, `Recall@5`, abstention, `p95 <= 300 ms` warm cache, zero-paid-API audit); (2) Frozen manual/rubric milestone audit on gitignored hash-verified open-licensed arXiv manifests |
| Load/fault | Cold/warm hover (`~200 ms` vs `>=500 ms`), queue crash/retry, duplicate upload, concurrent single-flight requests, quota exhaustion and all providers down |

Initial targets from PRD/FRD: term precision >=85%, retrieval Recall@5 >=85%, citation correctness >=95%, answer faithfulness >=90%, cached hover API p95 <=300 ms, agent task success >=90% (V2/V3), paid API spend zero, plus `token consumption`, `task completion time`, `document reconstruction fidelity` and usability checks. Record sample size, annotator agreement, model versions, environment, warm/cold state and uncertainty. Never commit third-party copyrighted PDFs into git—use local synthetic PDFs plus SHA-256-verified fetch manifests into gitignored `.eval_cache/`. Separate offline deterministic tests from opt-in bounded live inference tests. No release without P0 acceptance evidence and regression pass.

## 16. Traceability and implementation sequencing
| Phase | FR families | Technical exit gate |
|---|---|---|
| 01 POCs & Specs | TD / POC-01–04 | Parser/RAM/license benchmark, 512-tok embedding recall, live free-tier account check, span offset POC, HLD/ERD/OpenAPI |
| 02 Foundation | FR-01, FR-X | 4-container Docker boot, migrations, self-contained auth/CSRF/rate-limit and two-user isolation (`E2E-01`) |
| 03 Ingestion | FR-02, FR-04-001 | `SKIP LOCKED` worker, garbled/scanned gates, region crops, 512-tok index, deterministic base spans, retry/cancel (`E2E-15`) |
| 04 Reader | FR-03 | 3-pane reader, normalized blocks, PDF.js (JS off), V1 `My Notes`, lazy `Simplified`, accessibility (`E2E-02`, `E2E-13`) |
| 05 Concept | FR-04 | Split hover/click triggers, compact schema, Postgres `pg_advisory_lock` single-flight cache, feedback (`E2E-03`, `E2E-14`) |
| 06 RAG & Summary | FR-05–06 | Hybrid RAG (`<=1` rewrite), deterministic `[C#]` validation, lazy map-reduce `M06`, V1 gate (`E2E-04`–`06`, `E2E-11`) |
| 07 Math/vision | FR-07–08 | Lazy crop vision QA (`M08`), AST-whitelisted `--network=none` SymPy/NumPy (`M07`, `E2E-07`) |
| 08 Research | FR-09–10 | Rate-limited arXiv/OpenAlex/S2 (`M09`), paced comparison (`M10`), V2 gate (`E2E-08`) |
| 09 Learning | FR-11–12 | Unified `M12` mastery core (`30d` staleness), seed+private isolated `M11` graph, deletion/reset (`E2E-09`, `E2E-11`) |
| 10 Study/code | FR-13–14 | SM-2/MCQ/rubric study (`M13`), static `ast.parse()` + verified repo implementation (`M14`), V3 gate (`E2E-09`–`10`) |
| 11 Hardening | FR-X + regression | Security/XSS/SSRF audit, milestone eval rubric, reproducible demo |
| 12 Voice | FR-15 | Separate owner approval and V4 feasibility (`E2E-12`) |

Every task references individual FR IDs and tests. Next documents: HLD, physical ERD, UX, detailed OpenAPI spec, implementation backlog, evaluation dataset plan, `AGENTS.md`. Do not build all modules simultaneously.

## 17. Decisions and open risks
| ID | Decision / Risk | Status / Remaining Verification |
|---|---|---|
| TD-01 | Modular monolith + `SKIP LOCKED` worker (`ADR-001`, `ADR-004`) | Confirm local WSL2 RAM/CPU headroom; keep `api` slim without PDF parser models |
| TD-02 | Parser & OSS licenses (`POC-01`) | Benchmark `Docling` (MIT) vs `pypdfium2`/`pdfplumber`; restrict `PyMuPDF` (AGPLv3) unless accepted |
| TD-03 | Local ONNX retrieval + exact V1 scan (`ADR-003`) | Validate `BAAI/bge-small-en-v1.5` (512-tok) + MiniLM reranker latency/recall in `POC-02` |
| TD-04 | Self-contained FastAPI/Postgres auth (`DEC-002`, `ADR-002`) | Finalize Argon2id, CSRF and refresh-token rotation details in HLD/LLD |
| TD-05 | Gemini/Groq registry (`POC-03`) | Verify live account free eligibility, RPM/TPM/RPD, vision and data-privacy terms |
| TD-06 | Postgres-only V1 queue/locks (`ADR-001`) | Redis/Valkey & Celery deferred; validate `SKIP LOCKED` + `pg_advisory_lock` recovery |
| TD-07 | External sources (`DEC-004`) | V1 library + `arXiv`/`OpenAlex`; request free Semantic Scholar key before V2 `M09` |
| TD-08 | Retention & detached notes (`DEC-006`) | Detached `notes`/`M12` mastery default confirmed; confirm `0d` local backup policy in HLD |
| TD-09 | Performance & hover timing (`DEC-003`) | Benchmark `~200 ms` cached / `>=500 ms` uncached hover and CPU throughput on owner hardware |
| TD-10 | API budgets & consent (`DEC-007`) | Tune fail-fast `8–10s` hover / `60s` chat deadlines; verify `FR-X-006` consent-declined UX |
| TD-11 | Deployment | Local Docker Compose primary; remote hosting out of V1 scope without cost/RAM verification |
| TD-12 | Requirements alignment | Reconciled with `PRD.md v1.1`, `FRD.md v1.1` and `DECISION_LOG.md`; ready for `POC-01`–`04` and HLD/LLD |

## 18. Antigravity handoff
Canonical TDD path: `docs/TECHNICAL_DESIGN.md` alongside `docs/PRD.md`, `docs/FRD.md` and `docs/DECISION_LOG.md`. Next bounded steps: execute `POC-01`–`POC-04` and author HLD, physical ERD and OpenAPI v1 contracts referencing `FR-*` and `ADR-*` IDs. Check installed Antigravity model selector and quota per task; prefer available free-tier models. Official docs: https://antigravity.google/docs/models/ ; https://antigravity.google/docs/plan/ ; https://antigravity.google/docs/slash-commands/. Do not start Phase 02 application implementation until HLD/LLD and POC exit gates pass.
