# PaperLens AI — Database Design & ERD

**Version:** 1.1 | **Date:** 15 December 2026 | **Status:** Approved database baseline (v1.1) — POC-01..04 pending before migrations  
**Parents:** `docs/PRD.md` v1.1, `docs/FRD.md` v1.1, `docs/TECHNICAL_DESIGN.md` v1.1, `docs/SYSTEM_ARCHITECTURE.md` v1.1, `docs/DECISION_LOG.md` (`DEC-001`–`009`, `ADR-001`–`014`).

## 1. Scope and design principles
Derived from PRD, FRD, TDD and SYSTEM_ARCHITECTURE v1.1. This is a logical/physical design baseline, not an executed migration. Release V1 covers M01–M06; V2 M07–M10; V3 M11–M14; V4 M15 deferred. Target engine: **PostgreSQL 16 + pgvector >=0.8.0** (`ADR-014`). PostgreSQL is the single authoritative store for relational data, `SKIP LOCKED` job queues, `pg_advisory_lock` single-flight locks, and durable validated caches (`ADR-001`); Redis/Valkey and Celery are deferred from V1, and private storage holds PDFs and 150–200 DPI binary region crops. No paid API or hosted database is required. V1 authentication uses self-contained FastAPI + PostgreSQL Argon2id JWT/HTTP-only cookies behind an `AuthProvider` interface (`DEC-002`, `ADR-002`). SQLAlchemy and Alembic manage migrations; pin exact library versions after `POC-01`–`04`.

## 2. Conventions and ownership
All application entities have UUID primary keys (`id`), UTC `created_at` and mutable records `updated_at` (timestamptz), unless otherwise stated. Private records carry non-null `owner_id` referencing `users.id`, with `UNIQUE(owner_id, id)` on referenced parent tables. Every private foreign key includes `owner_id`; where a child has multiple version- or chunker-bound parents, include `version_id` (and `chunker_version` where applicable) in referenced unique keys and FKs as well. Nullable FKs are used only where detached retention is explicitly approved (e.g., `notes.paper_version_id` under `DEC-006`). IDs supplied by clients never establish authorization. Use `bigint` for byte counts, `integer` for ordering, `text` for source content, `boolean` for switches, `jsonb` for versioned flexible payloads (validated through Pydantic). Use `text` with `CHECK` or controlled lookup tables for states; avoid PostgreSQL enums until stable. Scores constrained to `[0,1]` where defined; all counters nonnegative. Explicitly index FK columns used in joins/deletion. All application tables live in a dedicated schema; extension/checkpointer schemas isolated where supported.

## 3. Core ER diagram (V1)
```mermaid
erDiagram
 USERS ||--o{ REFRESH_TOKENS : authenticates
 USERS ||--|| PROFILES : owns
 USERS ||--o{ CONSENT_EVENTS : records
 USERS ||--o{ PAPERS : owns
 PAPERS ||--o{ PAPER_VERSIONS : versions
 PAPER_VERSIONS ||--o{ SECTIONS : contains
 SECTIONS ||--o{ BLOCKS : contains
 PAPER_VERSIONS ||--o{ ASSETS : contains
 PAPER_VERSIONS ||--o{ CHUNKS : contains
 CHUNKS ||--|{ CHUNK_SPANS : maps
 BLOCKS ||--o{ CHUNK_SPANS : anchors
 PAPER_VERSIONS ||--o{ INDEX_GENERATIONS : indexes
 INDEX_GENERATIONS ||--o{ EMBEDDINGS : stores
 CHUNKS ||--o{ EMBEDDINGS : represents
 USERS ||--o{ CONCEPTS : owns
 CONCEPTS ||--o{ CONCEPT_OCCURRENCES : appears
 BLOCKS ||--o{ CONCEPT_OCCURRENCES : anchors
 PAPER_VERSIONS ||--o{ EXPLANATIONS : context
 CONCEPT_OCCURRENCES |o--o{ EXPLANATIONS : explains
 PAPER_VERSIONS ||--o{ SECTION_SIMPLIFICATIONS : simplifies
 PAPER_VERSIONS ||--o{ SUMMARIES : summarizes
 USERS ||--o{ CONVERSATIONS : owns
 CONVERSATIONS ||--o{ CONVERSATION_PAPERS : scopes
 PAPER_VERSIONS ||--o{ CONVERSATION_PAPERS : selected
 CONVERSATIONS ||--o{ MESSAGES : contains
 MESSAGES ||--o| GENERATED_ARTIFACTS : produces
 GENERATED_ARTIFACTS ||--o{ ARTIFACT_SOURCES : inputs
 GENERATED_ARTIFACTS ||--o{ ARTIFACT_CITATIONS : cites
 USERS ||--o{ EVIDENCE : owns
 EVIDENCE ||--o{ ARTIFACT_CITATIONS : supports
 PAPER_VERSIONS |o--o{ NOTES : detaches
 PAPER_VERSIONS ||--o{ BOOKMARKS : anchors
 PAPER_VERSIONS ||--o{ READING_PROGRESS : tracks
 PAPER_VERSIONS ||--o{ JOBS : processes
 JOBS ||--o{ JOB_ATTEMPTS : executes
 USERS ||--o{ DELETION_TOMBSTONES : audits
 USERS ||--o{ USAGE_LEDGER : meters
```
Diagram shows V1 core relational model (~36 V1 tables including `quota_windows`, `idempotency_records`, `feedback`, `embedding_models`). No `outbox_events` table in V1 (`ADR-001`). `GENERATED_ARTIFACTS` provides the shared citation-bearing output supertype for explanations, messages, summaries and section simplifications.

## 4. V1 data dictionary
Notation: common columns above omitted; `?` nullable; U = unique constraint. Relationships are owner-scoped unless explicitly system-wide. Tables below are logical migration candidates; do not create V2–V4 tables during foundation.

| Table | Additional columns (type or relationship) | Constraints / purpose |
|---|---|---|
| users | email citext, password_hash text?, auth_issuer text?, auth_subject text?, status text, deletion_epoch bigint | U(email); U(issuer,subject) where subject not null; Argon2id local credentials primary (`ADR-002`); active/deleting/deleted lifecycle |
| refresh_tokens | user_id FK users, token_hash text, expires_at timestamptz, revoked_at timestamptz?, replaced_by_id UUID? | U(token_hash); supports JWT/cookie session rotation, revocation & logout (`FR-01-001`) |
| profiles | user_id FK users, proficiency text, preferences jsonb, memory_enabled bool, memory_epoch bigint | U(user_id); current user settings; owner_id=user_id |
| consent_events | consent_kind text, granted bool, policy_version text, effective_at timestamptz | append only; latest `external_ai_consent` determines cloud AI permission (`FR-X-006`) |
| papers | title text, authors jsonb, abstract text?, source_url text?, canonical_arxiv_id text?, lifecycle text, deletion_epoch bigint, deleted_at timestamptz? | no circular `current_version_id` FK (`ADR-012`); partial U(owner_id, canonical_arxiv_id) WHERE lifecycle='active' AND deleted_at IS NULL |
| paper_versions | paper_id FK, version_number int, is_active bool, content_sha256 text, source_storage_key text, byte_count bigint, page_count int?, printable_ratio numeric?, parser_version text?, normalization_version text?, processing_status text, read_ready bool, retrieval_ready bool, published_at timestamptz?, deleted_at timestamptz?, failure_code text? | U(owner_id, paper_id, id); partial U(paper_id) WHERE is_active=true (`ADR-012`); partial U(owner_id, content_sha256) WHERE processing_status!='failed' AND deleted_at IS NULL; immutable once published |
| sections | version_id FK, parent_section_id FK?, ordinal int, title text, page_start int, page_end int | U(owner_id, version_id, ordinal); same-version parent; 1-based PDF pages; reject cyclic parents |
| blocks | version_id FK, section_id FK, ordinal int, block_type text, original_text text?, normalized_text text?, page_start int, page_end int, provenance jsonb, content_hash text | U(owner_id, version_id, ordinal); `normalized_text` holds canonical NFC/de-hyphenated text for `chunk_spans` & `concept_occurrences` (`ADR-006`) |
| assets | version_id FK, block_id FK?, asset_type text, storage_key text, mime_type text, sha256 text, page int, bbox jsonb?, caption text? | mandatory 150–200 DPI region crop keys for figures, tables & fallback equations (`ADR-006`); authorized API streaming only |
| chunks | version_id FK, ordinal int, chunk_text text, chunker_version text, content_hash text, search_vector tsvector | U(owner_id, version_id, chunker_version, id); U(owner_id, version_id, chunker_version, ordinal); `GIN` on `search_vector` |
| chunk_spans | version_id FK, chunk_id FK, block_id FK, ordinal int, start_offset int, end_offset int, page int | half-open Unicode code points into `blocks.normalized_text`; U(chunk_id, ordinal); split per page |
| embedding_models | model_key text, revision text, dimensions int, max_tokens int, distance_metric text, normalization text | system metadata; U(model_key, revision); e.g., `BAAI/bge-small-en-v1.5` (384-dim, 512-tok; `ADR-003`) |
| index_generations | version_id FK, model_id FK embedding_models, chunker_version text, status text, expected_count int, indexed_count int | U(owner_id, version_id, chunker_version, id); partial U(version_id) WHERE status='active' |
| embeddings | version_id FK, chunker_version text, generation_id FK, chunk_id FK, embedding vector(384) | U(generation_id, chunk_id); composite FKs `(owner_id, version_id, chunker_version, chunk_id)` & `(..., generation_id)` (`DB-10`); D finalized after `POC-02` |
| concepts | canonical_term text, sense_key text, display_term text, aliases jsonb | U(owner_id, sense_key); `owner_id`-isolated; curated public seed separated in V3 (`seed_concepts`) |
| concept_occurrences | version_id FK, concept_id FK, block_id FK, start_offset int, end_offset int, exact_text text, extractor_version text, confidence numeric?, suppressed_at timestamptz? | U(block_id, start_offset, end_offset, extractor_version); `suppressed_at` hides owner-reported inaccurate highlights (`FR-04-008`) |
| generated_artifacts | artifact_type text, status text, model_key text?, prompt_version text?, schema_version text, source_mode text?, generation_context_hash text, payload jsonb?, invalidated_at timestamptz? | `source_mode` nullable (used by RAG only; `DEC-003`); no payload for failed output unless explicitly labeled partial |
| artifact_sources | artifact_id FK, version_id FK | U(artifact_id, version_id); tracks all input papers (even uncited) for deletion invalidation (`FR-10-004`) |
| explanations | version_id FK, occurrence_id FK?, start_block_id FK?, start_cp int?, end_block_id FK?, end_cp int?, selection_hash text, artifact_id FK, depth text, status text, personalization_epoch bigint?, cache_key_hash text | nullable `occurrence_id` + cross-block selection fields (`ADR-013`); no `source_mode`; partial U(owner_id, cache_key_hash) WHERE status='completed' (`DB-05`); `pg_advisory_lock` single-flight |
| section_simplifications | version_id FK, section_id FK, proficiency text, artifact_id FK, config_hash text, status text | U(owner_id, version_id, section_id, proficiency, config_hash) WHERE status='completed'; lazy `M03` Simplified mode (`FR-03-002`) |
| conversations | title text, source_mode text, lifecycle text, revision bigint | owner scoped (`paper-only` vs `paper-plus-trusted-sources`); one paper V1, 2–5 in V2 `M10` |
| conversation_papers | conversation_id FK, version_id FK | U(conversation_id, version_id); scope changes increment revision; never widen retrieval silently |
| messages | conversation_id FK, ordinal bigint, role text, content text?, status text, artifact_id FK?, scope_revision bigint, client_message_id UUID, request_id UUID | U(conversation_id, ordinal); U(conversation_id, client_message_id, role) for idempotent SSE retry (`ADR-013`); `abstained`/`incomplete`/`complete` |
| evidence | version_id FK?, block_id FK?, chunk_id FK?, asset_id FK?, start_offset int?, end_offset int?, page int?, external_url text?, external_identifier text?, retrieved_at timestamptz?, content_hash text?, excerpt text?, evidence_kind text | composite FKs `(owner_id, version_id, block_id/chunk_id/asset_id)` + `CHECK` matching `evidence_kind` (`ADR-013`); no cross-version links |
| artifact_citations | artifact_id FK, evidence_id FK, ordinal int, claim_ref text, verification_status text | U(artifact_id, ordinal); `verified_id` vs `unverified_stripped` (`ADR-007`) |
| summaries | version_id FK, section_id FK?, artifact_id FK, summary_kind text, configuration_hash text | U(artifact_id); lazy on-demand overview/section cache (`FR-06-001/002`); NULL-safe unique key |
| notes | version_id FK?, block_id FK?, explanation_id FK?, title text, body text, note_kind text, anchor jsonb?, detached bool, paper_title_snapshot text?, section_snapshot text?, citation_snapshot jsonb? | `version_id` `ON DELETE SET NULL`; **detached by default** on paper deletion unless user opts into cascade (`DEC-006`); V1 `My Notes` (`FR-03-007`) |
| bookmarks | version_id FK, block_id FK, offset int?, label text? | `UNIQUE NULLS NOT DISTINCT (owner_id, version_id, block_id, offset)` (`PostgreSQL 16`; `DB-19`) |
| reading_progress | version_id FK, block_id FK?, offset int?, progress numeric, last_read_at timestamptz | U(owner_id, version_id); progress `[0,1]`; revision check prevents stale overwrite |
| feedback | artifact_id FK?, occurrence_id FK?, rating int?, reason_code text, comment text? | at least one valid target; private comments excluded from telemetry |
| jobs | version_id FK?, job_type text, stage text, status text, lease_until timestamptz?, fence bigint, attempt_count int, next_run_at timestamptz?, error_code text?, target_epoch bigint | `SKIP LOCKED` execution queue (`ADR-001`); partial U(version_id, job_type) WHERE status IN ('queued','processing') (`DB-12`) |
| job_attempts | job_id FK, attempt_no int, fence bigint, started_at timestamptz, finished_at timestamptz?, outcome text?, error_code text? | U(job_id, attempt_no); stale attempt cannot publish |
| idempotency_records | operation text, key text, body_hash text, result_ref UUID?, status text, expires_at timestamptz | owns HTTP request idempotency (`POST /papers`, `/import`); U(owner_id, operation, key); `409` on hash mismatch |
| quota_windows | provider text, model_key text, window_kind text, window_start timestamptz, reserved_requests int, reserved_tokens int, used_requests int, used_tokens int, circuit_open_until timestamptz? | U(provider, model_key, window_kind, window_start); atomic free-tier RPM/TPM/RPD tracking (`DB-17`) |
| usage_ledger | correlation_id UUID, request_id UUID, call_no int, provider text, model_key text, input_tokens int?, output_tokens int?, reserved_tokens int, status text, latency_ms int?, outcome text?, quota_window text | U(owner_id, request_id, call_no); redacted operational audit (`FR-X-010`, `FR-X-011`) |
| deletion_tombstones | target_type text, target_id UUID, target_epoch bigint, deleted_at timestamptz | immutable marker (`owner_id`, `target_type`, `target_id`, `target_epoch`) for restore tombstone replay (`ADR-014`); execution handled by `jobs` |

`users`, `embedding_models`, and `quota_windows` (plus V3 `seed_concepts` / `seed_concept_edges`) are exceptions to the `owner_id` convention. `profiles` uses its user FK as owner identity; shared configuration/seed tables hold zero tenant content. Source-linked generated artifacts retain explicit lineage (`artifact_sources`), while detached `notes` retain immutable snapshot fields under `DEC-006`. Avoid JSON arrays of IDs as the sole authorization or lineage mechanism.

## 5. V2/V3/V4 extension schema
| Release/module | Tables and fields | Rules |
|---|---|---|
| V2 M07/M08 | equation_analyses(version_id,block_id,artifact_id,verification_kind); visual_analyses(version_id,asset_id,artifact_id,modality) | generated_artifacts stores typed explanation, AST-sandbox numeric examples, assumptions; 150–200 DPI crop & caption-only mode recorded |
| V2 M09 | discovery_runs(query,filters,status); discovery_results(run_id,external_id,source_url,metadata,rank); research_cache_entries(policy_key,payload,expires_at) | private queries owner-scoped; only public metadata may use explicitly approved shared cache; arXiv/OpenAlex/S2 rate & license policy enforced |
| V2 M10 | comparisons(artifact_id,title,status); comparison_papers(comparison_id,version_id,ordinal) | explicit 2–5 paper scope initially; artifact_sources includes all inputs; deleting an input invalidates report (`FR-10-004`) |
| V3 M11 | seed_concepts(sense_key,canonical_term); seed_concept_edges(from_id,to_id,edge_type); concept_edges(from_concept_id,to_concept_id,edge_type,confidence,status,artifact_id?); edge_evidence(edge_id,evidence_id); concept_mastery(concept_id,state,confidence,last_assessed_at,source_type,confirmed_at?,revision); learning_paths(artifact_id,status); learning_path_steps(path_id,concept_id,ordinal) | curated public seed taxonomy + `owner_id`-isolated private nodes/edges (`FR-11-001`); no self-loops; bounded cycle-safe CTE traversal; `concept_mastery` is single mastery store (`30d` staleness) |
| V3 M12 | learning_events(concept_id,event_kind,evidence_ref?,delta_state,revision); memory_items(concept_id?,kind,value_json,confidence,source_type,source_artifact_id?,memory_epoch,status); memory_sources(memory_id,version_id); memory_events(memory_id?,action,revision); graph_thread_registry(thread_id,conversation_id?,graph_version,scope_revision,memory_epoch,status) | opt-in; `memory_items` restricted to non-mastery prefs/difficulties/goals (`ADR-014`); `learning_events` drives `concept_mastery` (blocking `M02`/`M14` direct writes); `graph_thread_registry` strictly V2–V3 |
| V3 M13 | flashcards(concept_id?,artifact_id,front,back); assessments(artifact_id,title,difficulty); assessment_questions(assessment_id,ordinal,prompt,answer_key,rubric); assessment_attempts(assessment_id,status,submitted_at?); attempt_answers(attempt_id,question_id,response,score?,feedback_artifact_id?); review_schedule(flashcard_id,next_due_at,interval_days,revision); review_events(flashcard_id,rating,reviewed_at) | answer keys hidden before reveal; rubric and questions versioned by immutable assessment; scoring corrections recorded; deterministic SM-2 UTC due dates with user timezone for display |
| V3 M14 | implementation_guides(artifact_id,version_id,guide_kind); repository_links(guide_id,url,verification_status,verified_at?) | static `ast.parse()`-checked illustrative snippets, assumptions and verified external links; no arbitrary execution |
| V4 M15 | voice_sessions(conversation_id,status,consent_version,started_at,ended_at?); optional retained_audio(session_id,storage_key,expires_at) | no audio retained by default; separate explicit retention consent; deferred |

Every extension table inherits the ownership, timestamps and FK conventions in section 2. V1 conversations rely solely on `conversations`/`messages` (`ADR-005`); introduce `graph_thread_registry` and checkpointer tables strictly in V2–V3. No duplicate authoritative graph message history: `messages` remain canonical while checkpoints hold short-lived resumable execution state deleted atomically via `graph_thread_registry` (`FR-X-008`).

```mermaid
erDiagram
 CONCEPTS ||--o{ CONCEPT_EDGES : source
 CONCEPTS ||--o{ CONCEPT_EDGES : target
 CONCEPT_EDGES ||--o{ EDGE_EVIDENCE : justified
 EVIDENCE ||--o{ EDGE_EVIDENCE : supports
 CONCEPTS ||--o| CONCEPT_MASTERY : assessed
 USERS ||--o{ MEMORY_ITEMS : consents
 MEMORY_ITEMS ||--o{ MEMORY_SOURCES : derived
 PAPER_VERSIONS ||--o{ MEMORY_SOURCES : source
 LEARNING_PATHS ||--o{ LEARNING_PATH_STEPS : orders
 CONCEPTS ||--o{ LEARNING_PATH_STEPS : teaches
 ASSESSMENTS ||--o{ ASSESSMENT_QUESTIONS : contains
 ASSESSMENTS ||--o{ ASSESSMENT_ATTEMPTS : attempted
 ASSESSMENT_ATTEMPTS ||--o{ ATTEMPT_ANSWERS : includes
 ASSESSMENT_QUESTIONS ||--o{ ATTEMPT_ANSWERS : answered
 FLASHCARDS ||--o| REVIEW_SCHEDULE : due
 FLASHCARDS ||--o{ REVIEW_EVENTS : reviewed
 COMPARISONS ||--o{ COMPARISON_PAPERS : selects
 PAPER_VERSIONS ||--o{ COMPARISON_PAPERS : compares
```

## 6. Embeddings, hybrid retrieval and indexes
- Proposed initial local model: **`BAAI/bge-small-en-v1.5`** (512-token max, 384 dimensions, cosine similarity, MIT license via ONNX/`fastembed`) paired with `350–500` token section-aware chunks (`50–70` overlap; `ADR-003`), replacing 256-token `all-MiniLM-L6-v2` to prevent silent tail truncation. `D=384` remains provisional until `POC-02` benchmark. Record exact revision and preprocessing. Reject wrong dimension, nonfinite or zero-norm vectors. Re-embed when model/chunk configuration changes; never search across mixed generations.
- Exact filtered cosine search over authorized, active version scope first (`WHERE owner_id = :u AND version_id = :v`, <5 ms for 50-page V1 papers with 100% recall). Add HNSW (`vector_cosine_ops`) only in V2/V3 after multi-paper filtered recall/latency benchmarking (`hnsw.iterative_scan` on `pgvector >=0.8.0`). Never broaden scope to fill top-k. `GIN` on `search_vector` supports sparse retrieval; benchmark `'simple'` vs `'english'` FTS on ML acronyms (`L2`, `RoPE`, `GPT-4`) in `POC-02`.
- Dense and sparse top-20 candidates (configurable) → reciprocal rank fusion → lightweight ONNX cross-encoder rerank (top 12–20, bypass if CPU latency exceeds budget) → 5–8 evidence chunks (`k_per_paper` partitioned in `M10`; `ADR-010`). Preserve stable tie-breaking by chunk ID. Capture retrieval rank/latency without private text in logs.
- B-tree & partial indexes: `users(email)`; `refresh_tokens(user_id, expires_at)`; `papers(owner_id, lifecycle, updated_at)`; `paper_versions(owner_id, paper_id, processing_status)`, active hash & active version partial unique indexes; `sections/blocks/chunks(owner_id, version_id, ordinal)`; `occurrences(owner_id, block_id, start_offset)`; `explanations(owner_id, cache_key_hash)` + completed partial unique index; `conversations(owner_id, updated_at)`; `messages(owner_id, conversation_id, ordinal)`; `artifact_sources(owner_id, version_id)`; `evidence(owner_id, version_id)`; `jobs(status, next_run_at)` & `jobs(status, lease_until)` (`SKIP LOCKED`); `quota_windows(provider, model_key, window_kind, window_start)`; `review_schedule(owner_id, next_due_at)`; `usage_ledger(owner_id, created_at)`. Add reverse FK indexes for deletion and graph traversal; avoid redundant indexes covered by unique prefixes.
- Index generation publish transaction locks version, verifies active owner and expected count and stage, retires prior generation and activates replacement. Rebuild/search race: pin generation per request and revalidate on final response; old vectors inaccessible to new queries, cleanup after in-flight requests finish or expire.

## 7. Tenant isolation and auth
FastAPI `AuthProvider` verifies Argon2id password login, signed JWT/HTTP-only cookies, CSRF tokens and `/auth/*` rate limits (`ADR-002`), resolving verified `users.id`. No caller-supplied owner ID accepted as authority. Repositories explicitly constrain owner, paper scope, version and lifecycle. Add RLS defense in depth using strict role separation (`migrator` owns DDL; `app_runtime` & `worker_runtime` carry `NOBYPASSRLS` + `NOINHERIT`), `FORCE ROW LEVEL SECURITY` where appropriate, and mandatory **transaction-local `SET LOCAL app.owner_id = '...'`** inside explicit transaction blocks (`BEGIN ... COMMIT`, never session-level `SET`) with pool reset hygiene (`pool_reset_on_return`) (`DB-16`). Foreign keys and unique constraints can bypass RLS checks, so composite ownership keys remain mandatory. Cache keys include `owner_id` and relevant version/epoch, and authorization is checked before hit delivery. Denied resources return generic not-found without leaking existence. Check cross-owner writes, joins, vector queries, checkpoint access, assets and background jobs with two-user tests (`E2E-01`).

Illustrative SQL only (not executable migration):
```sql
-- Example parent and child ownership constraints (no circular current_version_id FK; ADR-012)
ALTER TABLE papers ADD UNIQUE (owner_id, id);
ALTER TABLE paper_versions ADD FOREIGN KEY (owner_id, paper_id)
  REFERENCES papers(owner_id, id);
CREATE UNIQUE INDEX uq_paper_versions_active
  ON paper_versions (paper_id) WHERE is_active = true;
ALTER TABLE papers ENABLE ROW LEVEL SECURITY;
ALTER TABLE papers FORCE ROW LEVEL SECURITY;
CREATE POLICY own_papers ON papers
  USING (owner_id = NULLIF(current_setting('app.owner_id', true), '')::uuid)
  WITH CHECK (owner_id = NULLIF(current_setting('app.owner_id', true), '')::uuid);
```
The example omits lifecycle restrictions, grants, role setup and transaction context; full migrations must cover those. Using `uq_paper_versions_active` avoids circular delete cascade locks cleanly.

## 8. Storage and provenance
Private storage key generated by server (`attempt_id` staging prefix during ingestion); never use uploaded filename as path. Store PDF/150–200 DPI PNG region crops outside public frontend; DB stores hashes, size, content type and opaque keys. Compute SHA-256 and check duplicate/version identity before permanent storage (`ADR-009`); reconcile orphan temp files. Preserve `original_text` and deterministic `normalized_text` (NFC Unicode, expanded ligatures, de-hyphenated line breaks; `ADR-006`) separately from generated `section_simplifications` (`FR-03-002`) and `summaries`. Page numbering, block order and half-open Unicode code-point offsets into `normalized_text` are canonical; client maps code points to UTF-16 positions (`POC-04`). For multi-page spans, split `chunk_spans` per page and store exact provenance. If source extraction uncertain, flag partial and show original PDF/crop; do not manufacture coordinates. `CitationVerifier` checks ownership, version, source text/hash and support status; external citations store retrieved URL, timestamp and permitted evidence, not model-invented URLs.

## 9. Transactions, lifecycle and concurrency
Upload: stream bounded file (`25 MB / 50p`) to temp, compute SHA-256, verify active partial unique hash / canonical arXiv ID (`ADR-009`, `DB-11`), move under `attempt_id` private key, and atomically create `paper_versions` + `jobs` (`SKIP LOCKED`) + `idempotency_records` (no `outbox_events`; `ADR-001`). Identical idempotent retry returns authorized result; same key with mismatched `body_hash` returns `409 Conflict`. Publication: stage blocks, region crops, chunks and vectors; acquire `SELECT ... FOR UPDATE` on `papers`, verify `lifecycle = 'active'` and matching `deletion_epoch` + `fence`, flip `paper_versions.is_active = true` atomically (`ADR-012`); readable partial article can exist before `retrieval_ready`. Parser failure leaves unpublished artifacts hidden. Processing states `queued`/`processing`/`ready`/`partial`/`failed`/`canceled` (retry permitted from `failed` or `partial`, guarded by active-job partial unique index; `DB-12`). Separate lifecycle `active`/`deleting`/`deleted`; deleted status wins over processing state.

Workers: claim due job with `SELECT FOR UPDATE SKIP LOCKED`, increment fence and lease; never hold transaction during external or sandbox calls. Heartbeat/renew lease with matching fence. Every publish checks fence, owner, `deletion_epoch` and target status inside transaction. Retry bounded transient errors; persist sanitized reason. Lock order `owner -> paper -> version -> job -> artifact` where needed; deadlocks retried within bounded policy.

Chat: store user message and assistant placeholder before streaming (`U(conversation_id, client_message_id, role)`; `ADR-013`); reserve `ordinal` under parent conversation `FOR UPDATE` lock; no long transaction across LLM call. Persist validated `[C#]` citations, evidence and final/abstained message atomically after rechecking scope/version (`ADR-007`). Cancelled/incomplete stream never marked complete. Hover: scoped cache key includes `owner_id`, `paper_version_id`, context/selection hash, `depth`, `generation_version` (and `personalization_epoch` in V3; **no `source_mode`**, `DEC-003`). Coordinate concurrent misses via PostgreSQL `pg_advisory_lock` + `explanations.status` + partial unique completed index (`ADR-001`, zero Redis). Never store failed responses as `completed`.

Quota: reserve estimated request/token allowance atomically in `quota_windows` (`INSERT ... ON CONFLICT DO UPDATE`); `usage_ledger` reconciles actual provider usage and records unknown usage conservatively (`DB-17`). No paid fallback, bounded retries, cooldown on exhausted model; never store API keys in database. External consent checked via latest `consent_events` before call and before background persistence (`FR-X-006`).

## 10. Data deletion and retention
Delete request transaction tombstones target, increments `deletion_epoch`, writes immutable `deletion_tombstones` marker (`ADR-014`), cancels active jobs, and enqueues `jobs(job_type = 'cleanup')`. Every access path (reader, search, cache, citations, downloads) denies tombstoned records immediately. Cleanup worker drains active ingestion leases (`ADR-009`), removes dependent private rows, vectors, `attempt_id` files/crops, chats, annotations and private `explanations`, and invalidates multi-paper `generated_artifacts` (`artifact_sources` -> set `invalidated_at = now()`, `status = 'invalidated'` and clear `evidence` references safely in FK order; `DB-14`). Under `DEC-006`, study `notes` (`paper_version_id ON DELETE SET NULL` + `paper_title_snapshot`/`citation_snapshot`, `detached = true`) and `M12` mastery remain detached by default unless the user opts into cascade removal. Graph edge evidence derived solely from deleted paper is removed or recomputed; never recreate deleted memory without renewed consent. Memory reset increments `memory_epoch`, clears opted-in `concept_mastery`/`memory_items`/`learning_events` and personalized caches while preserving ordinary reading. Account deletion revokes `refresh_tokens` and removes all user data. Proposed targets: physical cleanup `24h` under healthy worker; local Docker volume backups `0d` by default (`30d` cap if enabled, replaying `deletion_tombstones` on restore).

## 11. Migration and rollout strategy
Use SQLAlchemy and Alembic with `PostgreSQL 16 + pgvector >=0.8.0` (`ADR-014`); review generated migrations manually. **Do not create V2–V4 or LangGraph checkpoint tables in V1 migrations (`Task 10`).** Recommended V1 migration order:
1. `0001_roles_extensions`: `pgvector` extension, schema, `migrator`/`app_runtime (NOBYPASSRLS)`/`worker_runtime` roles.
2. `0002_auth_workspace`: `users`, `refresh_tokens`, `profiles`, `consent_events`, `quota_windows`, `usage_ledger`, `idempotency_records`.
3. `0003_papers_ingestion`: `papers`, `paper_versions`, `sections`, `blocks`, `assets`, `jobs`, `job_attempts`, `deletion_tombstones`.
4. `0004_rag_indexing`: `embedding_models`, `chunks` (`GIN`), `chunk_spans`, `index_generations`, `embeddings vector(384)` (after `POC-02`).
5. `0005_concepts_rag_notes`: `concepts`, `concept_occurrences`, `generated_artifacts`, `artifact_sources`, `explanations`, `section_simplifications`, `summaries`, `conversations`, `conversation_papers`, `messages`, `evidence`, `artifact_citations`, `notes`, `bookmarks`, `reading_progress`, `feedback`.

Apply V2 (`M07`–`M10`), V3 (`M11`–`M14`, `graph_thread_registry`), and V4 (`M15`) tables in their respective release milestones. Run `alembic upgrade head` via a dedicated one-shot Docker `migrator` init container/job before `api`/`worker` start. Use expand/backfill/validate/contract for breaking changes and test empty-DB + downgrade/forward-recovery in CI. Use synthetic fixtures and gitignored SHA-256-verified open-licensed fetch manifests (`ADR-011`).

## 12. Requirements traceability
| FRD module | Main tables / control |
|---|---|
| FR-01 | `users`, `refresh_tokens`, `profiles`, `consent_events`, `papers`, `reading_progress` |
| FR-02 | `paper_versions`, `sections`, `blocks`, `assets`, `chunks`, `chunk_spans`, `embeddings`, `jobs`, `job_attempts` |
| FR-03 | `sections`, `blocks`, `assets`, `section_simplifications`, `reading_progress`, `bookmarks`, `notes` |
| FR-04 | `concepts`, `concept_occurrences`, `explanations`, `generated_artifacts`, `feedback` |
| FR-05 | `conversations`, `conversation_papers`, `messages`, `evidence`, `artifact_citations`, `index_generations` |
| FR-06 | `summaries`, `generated_artifacts`, `artifact_citations` |
| FR-07/08 | `equation_analyses`, `visual_analyses`, `assets`, `evidence` |
| FR-09/10 | `discovery_runs`, `discovery_results`, `research_cache_entries`, `comparisons`, `comparison_papers` |
| FR-11/12 | `seed_concepts`, `seed_concept_edges`, `concept_edges`, `concept_mastery`, `learning_events`, `learning_paths`, `memory_items`, `graph_thread_registry` |
| FR-13/14 | `assessments`, `flashcards`, `review_schedule`, `implementation_guides`, `repository_links` |
| FR-15 | deferred `voice_sessions`, consent, optional `retained_audio` |
| FR-X shared | composite ownership FKs + `SET LOCAL` RLS, `idempotency_records`, `quota_windows`, `usage_ledger`, `deletion_tombstones`, `consent_events` |

## 13. Acceptance and database validation matrix
| Test | Pass condition |
|---|---|
| Migration clean install and upgrade | V1 migrations (`0001`–`0005`) build reproducibly without V2–V4 tables; constraints/indexes present; downgrade/forward checks pass |
| Tenant isolation & RLS pool hygiene | two owners cannot read/write/link/search each other's records; pooled `SET LOCAL app.owner_id` resets cleanly on rollback/reuse (`POC-04`) |
| Source integrity | cross-version `evidence`/`embeddings`/`chunker_version` mismatch rejected; citation anchor round-trips exact normalized text and page |
| Duplicate upload & active version | concurrent identical uploads yield single active `paper_versions` row; `is_active` partial unique index prevents dual active versions |
| Idempotency & SSE retry | mismatched `Idempotency-Key` body returns `409`; SSE retry with `client_message_id` avoids duplicate assistant turns |
| Vector generation & FTS | dimension mismatch rejected; incomplete generation invisible; `BAAI/bge-small-en-v1.5` + `'simple'`/`'english'` FTS benchmarked (`POC-02`) |
| Queue & single-flight recovery | `SKIP LOCKED` worker crash replays safely; stale fence cannot publish; `pg_advisory_lock` single-flight coalesces concurrent misses |
| Cancellation/deletion race | active-lease drain + `papers FOR UPDATE` prevents orphan files/rows; detached `notes` snapshots survive paper deletion (`DEC-006`, `E2E-11`) |
| Cache isolation | no reuse across `owner_id`, `paper_version_id`, context/selection span, `depth`, `generation_version` or `personalization_epoch`; cross-block selections persist |
| Chat & Memory | incomplete/abstained stream statuses accurate; `M12` opt-out blocks writes; reset clears `concept_mastery`/`memory_items`/`learning_events` |
| Quota & Restore | atomic `quota_windows` reservation prevents budget breach; zero paid calls; backup restore replays `deletion_tombstones` |
| Performance & Local footprint | `EXPLAIN ANALYZE` on filtered `pgvector` + `GIN`; confirm local disk (`~1–2.5 GB` for 100 papers × 50p) and RAM targets |

## 14. Open decisions and proof-of-concept gates
Resolved v1.1 design decisions (`DEC-001`–`DEC-009`, `ADR-001`–`ADR-014`): `PostgreSQL 16 + pgvector >=0.8.0`, Postgres-only V1 queue/advisory locks (`no Redis/outbox`), self-contained `Argon2id` + `refresh_tokens` auth (`no Supabase Auth`), detached-by-default `notes` snapshots, `no source_mode` on `M04`, nullable `explanations.occurrence_id` + `status`, `no circular papers.current_version_id FK`, `client_message_id` chat retries, `quota_windows`, `section_simplifications`, and `BAAI/bge-small-en-v1.5` (384-dim, 512-tok) candidate. Remaining empirical validations before Alembic `0001+` migrations:
- `POC-01`: `Docling` vs `pypdfium2`/`pdfplumber` output parity with `blocks.normalized_text`, `ToUnicode` ratio, and crop sizing.
- `POC-02`: `BAAI/bge-small-en-v1.5` (`D=384`) `Recall@5`, `'simple'` vs `'english'` FTS acronym matching, and exact vs HNSW threshold.
- `POC-03`: Live Gemini/Groq response headers/usage reconciliation against `quota_windows`.
- `POC-04`: Unicode code-point <-> UTF-16 offset round-trip and SQLAlchemy pooled `SET LOCAL app.owner_id` isolation tests.

No migrations, SQL execution, benchmarks or live API calls were performed in authoring this baseline.

## 15. References and Antigravity handoff
- PostgreSQL row security: https://www.postgresql.org/docs/current/ddl-rowsecurity.html
- pgvector: https://github.com/pgvector/pgvector
- Canonical path: `docs/DATABASE_DESIGN.md` alongside `docs/PRD.md`, `docs/FRD.md`, `docs/TECHNICAL_DESIGN.md`, `docs/SYSTEM_ARCHITECTURE.md` and `docs/DECISION_LOG.md`. Reconciled as **v1.1**; ready for **UI/UX Design (`docs/UI_UX_DESIGN.md`)** and Phase 01 POCs (`POC-01`–`04`). Do not generate Alembic migrations or application code until UI/UX Design, API contracts and POC exit gates pass.
