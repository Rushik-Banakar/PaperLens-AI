# PaperLens AI — API Specification

Version 1.1 | 16 December 2026 | Phase 01, document 07 | Reconciled v1.1 API baseline (`T-01-05`)

Parents: `PRD.md` (v1.1), `FRD.md` (v1.1), `DECISION_LOG.md` (`DEC-001`–`009`, `ADR-001`–`018`), `TECHNICAL_DESIGN.md` (v1.1), `SYSTEM_ARCHITECTURE.md` (v1.1), `DATABASE_DESIGN.md` (v1.1), `STITCH_DESIGN_MAPPING.md` (`Project ID: 4662369444299731621`, `24` screens verified). This document specifies reconciled HTTP contracts ahead of FastAPI/Pydantic implementation (`T-02-03`+); generate and test live OpenAPI schemas during Phase 02+. Strictly zero paid API spend.

## 1. Protocol and conventions

Base `/api/v1`; JSON UTF-8 except multipart uploads, binary downloads and SSE. UUIDs for internal IDs, opaque strings for external IDs, UTC RFC3339 timestamps, `snake_case` JSON fields. Use HTTPS outside localhost.

Self-contained authentication via FastAPI + PostgreSQL (`ADR-002`; `C-01`): `Argon2id` password hashing, rotated hashed `refresh_tokens`, and `HttpOnly; SameSite=Lax` JWT access/refresh cookies paired with CSRF/Origin checks on state-changing requests (`POST`/`PUT`/`PATCH`/`DELETE`). API derives caller `owner_id` exclusively from verified server auth sessions, sets `SET LOCAL app.owner_id` per transaction inside `app_runtime` (`NOBYPASSRLS`, `POC-04`), and ignores any client-supplied owner fields. Public `GET /health` exposes no secrets. CORS allowlist; no wildcard credentialed origins. Private resources return non-disclosing `404` for nonexistent or unauthorized IDs. All example payloads are illustrative.

Successful reads return resource object; collections return `{items:[], next_cursor:null}`. Cursor opaque and bound to owner/filter/sort; default limit 20, max 100, stable ordering with ID tie-breaker. Mutations return resource or job reference: `201` created, `202` accepted, `204` successful deletion without body. Asynchronous deletion returns `202` with cleanup job and immediate transactional access revocation (`deletion_tombstones`). `Idempotency-Key` required for upload/import, generation, conversation turns, retries and other duplicated mutations; same key and SHA-256 payload return original resource; different payload with same key returns `409 Conflict`. Keys scoped by `(owner_id, scope, idempotency_key)` with 24h retention (`DATABASE_DESIGN.md`). Mutable resource `PATCH`/`PUT` requires `expected_revision` (or `If-Match`); stale revisions return `409`. All bounds and quota limits are configurable via environment/config.

## 2. Error envelope and statuses

```json
{"code":"QUOTA_EXHAUSTED","message":"AI generation is temporarily unavailable.","request_id":"req-example","retryable":true,"retry_after":60,"details":[]}
```

Use canonical field `message` (`C-08`, never `safe_message`) containing sanitized user-safe text without stack traces, internal SQL/paths, raw PDFs, or provider credentials:
`400` invalid input or unsupported operation; `401` missing/invalid session or CSRF mismatch; `403` policy/consent denial (`CONSENT_REQUIRED`, not private resource existence); `404` unknown/unauthorized resource; `409` conflict, stale revision (`VERSION_CONFLICT`), duplicate paper/turn, or invalid transition; `413` file too large (`>25 MB`); `415` unsupported media; `422` field validation; `429` caller/provider quota (`Retry-After` only when known, never invented); `503` dependency unavailable; `500` sanitized unexpected failure. Normalize FastAPI `RequestValidationError` into the same envelope. Error codes include `INVALID_PDF`, `UNSUPPORTED_SCAN`, `DUPLICATE_PAPER`, `VERSION_CONFLICT`, `PAPER_NOT_READY`, `CONSENT_REQUIRED`, `INSUFFICIENT_EVIDENCE` (normally returned as a qualified AI status rather than HTTP failure), `QUOTA_EXHAUSTED`, `PROVIDER_UNAVAILABLE`, `JOB_NOT_CANCELABLE`, `SOURCE_REMOVED`.

## 3. Shared data contracts

- `Paper`: `id`, `title`, `authors[]`, `year` nullable, `domain` nullable, `active_version_id` nullable (`paper_versions.is_active`, `ADR-012`), `status`, `reader_available`, `retrieval_available`, `enrichment_status`, `reading_progress`, `last_opened_at`, `revision`, `created_at`. Processing states `queued`/`processing`/`ready`/`partial`/`failed`/`canceled`; lifecycle `active`/`deleting`/`deleted` (`deletion_tombstones` immediately blocks access).
- `Job`: `id`, `type` (`ingest`/`cleanup` etc.), `resource_id`, `state` (`queued`/`running`/`succeeded`/`partial`/`failed`/`cancel_requested`/`canceled`), `stage`, `completed_stages[]`, `error` nullable, `retryable`, `revision`, timestamps. No fabricated completion percent. Worker fencing (`fence_token`) and `deletion_epoch` checks before publish.
- `SourceAnchor`: `paper_id`, `version_id`, `section_id` nullable, `block_id` nullable, `page_number` (1-based), `start_offset`/`end_offset` nullable (half-open Unicode code-point offsets into canonical `NFC` `blocks.normalized_text`, `POC-04`), `asset_id` nullable. JS clients convert code-point offsets to UTF-16 indices (`0` drift verified in `POC-04`). Verify span text before highlighting; missing anchors marked explicitly unavailable.
- `Evidence`: `id`, `kind` (`paper`/`external`), `anchor` or external `url` plus `title`, `retrieved_at`, `excerpt`, `availability`. External metadata/abstracts (`evidence_kind='external'`) are strictly separated from uploaded full-text evidence and cannot substantiate unverified full-text claims.
- `Citation`: `evidence_id`, `claim_ids[]`, `label`, `availability`. Server `CitationVerifier` (`ADR-007`) resolves authorized evidence deterministically; never trust model-generated IDs/URLs without SQL/hash verification. RAG chat `source_mode` accepts `paper_only` or `paper_plus_sources` (where `paper_plus_sources` retrieves across the user's indexed library + rate-limited arXiv/OpenAlex abstracts when `external_ai_consent=true`).
- `Artifact`: `id`, `kind`, `status` (`complete`/`partial`/`insufficient_evidence`/`abstained`/`failed`/`canceled`/`stale`), `payload`, `citations[]`, `paper_version_ids[]`, `generated_at`, `generation_version`, `model_metadata` (safe provider/model identifiers only), `coverage`, `warnings[]`. Original prose, AI paraphrases (`Simplified` / `"Not authored by ..."`), external abstracts, and illustrative examples are explicitly separated. No hidden chain-of-thought reasoning traces or internal prompts exposed.
- `Explanation` (`M04`, `C-03`): artifact fields plus `term`, `occurrence_id` nullable (supports deterministic highlights OR bounded cross-block `selection` + `selection_hash`, `ADR-013`), `depth` (`beginner`/`intermediate`/`advanced`), **`simple_definition`**, **`role_in_paper`**, **`illustrative_example`** nullable, `prerequisites[{concept_id, label}]` (depth `<= 5`), `cached` boolean. **No `source_mode`** on `M04` requests or cache keys (`DEC-003`).
- `Profile`: `id`, `email`, `display_name`, `proficiency`, `interests[]`, `preferences`, `memory_enabled` (false/locked in V1 until V3 `M12`), **`external_ai_consent`** boolean (`C-08`, backed by append-only `consent_events`), `revision`.

## 4. V1 endpoint inventory (`M01`–`M06`)

Paths relative to `/api/v1`. Every private endpoint enforces `owner_id` isolation via auth session + PostgreSQL `FORCE RLS` (`POC-04`). Generation endpoints accept `Idempotency-Key`; return `200` on existing cached artifact or `202` when queued unless synchronous or SSE stream. Required IDs, sizes, and enums validated by Pydantic v2. Screen numbers align with [`docs/STITCH_DESIGN_MAPPING.md`](./STITCH_DESIGN_MAPPING.md).

| Method/path | Request / filters | Response | Requirement / screen |
|---|---|---|---|
| `GET /health` | none | safe DB/dependency health (`200`/`503`) | Foundation (`T-02-01`) |
| `POST /auth/register` | `email`, `password`, optional `display_name` | User + Profile + auth cookies `201` | `FR-01-001` (`C-01`) `S02` |
| `POST /auth/login` | `email`, `password` | User + Profile + auth cookies `200` | `FR-01-001` (`C-01`) `S02` |
| `POST /auth/logout` | CSRF header + cookie | `204` (revokes `refresh_token`, clears cookies) | `FR-01-001` (`C-01`) `S02`/`S23` |
| `POST /auth/refresh` | CSRF header + refresh cookie | rotated cookies + expiry `200` | `FR-01-001` (`C-01`) `ADR-002` |
| `GET /me` | none | `Profile` | `FR-01-001`/`003` `S03`–`04`, `S23` |
| `PATCH /me` | profile, preferences, `external_ai_consent`, `expected_revision` | `Profile` (`consent_events` appended on toggle) | `FR-01-003`/`FR-X-006` `S04`, `S23` |
| `GET /me/dashboard` | none | live DB counts, recent papers, saved concepts, nullable study time | `FR-01-002` `S05` |
| `DELETE /me` | explicit confirmation, `expected_revision` | cleanup `Job 202` + session revocation | `FR-01-005` `S23` |
| `GET /papers` | `q`, `domain`, `status`, `reading_status`, `sort`, `cursor`, `limit` | `Paper` collection | `FR-01-002` `S06` |
| `POST /papers` | multipart PDF (`<=25 MB`, `<=50p`), optional `title`, `Idempotency-Key` | `{paper_id, version_id, job_id, status} 202`; duplicate hash handling per `ADR-009` (`200`/`409`) | `FR-02-001`/`002` (`C-02`) `S07` |
| `POST /papers/import` | `arxiv_url_or_id`, `Idempotency-Key` | same as `POST /papers` (`202`; SSRF allowlisted) | `FR-02-001`/`FR-X-005` `S07` |
| `GET /papers/{id}` | none | `Paper` | `FR-02-003` `S08` |
| `GET /papers/{id}/deletion-impact` | none | `{versions_count, chunks_count, explanations_count, conversations_count, notes_count, default_notes_policy:"detach"}` | `FR-01-005`/`DEC-006` (`C-07`) `S06` |
| `DELETE /papers/{id}` | query/body `delete_notes=false`, `delete_memory=false`, `expected_revision`, confirmation | cleanup `Job 202` + immediate `deletion_tombstones` lock | `FR-01-005`/`DEC-006` (`C-07`) `S06` |
| `GET /jobs/{id}` | none | `Job` | `FR-02-003` `S08` |
| `POST /jobs/{id}/retry` | `expected_revision`, `Idempotency-Key` | `Job 202` (from `failed`/`partial` only) | `FR-02-007` `S08` |
| `POST /jobs/{id}/cancel` | `expected_revision` | `Job 202` | `FR-02-007` `S08` |
| `GET /papers/{id}/article` | `version_id`, `section_id`, `cursor` | ordered sections/blocks, `assets`, anchors, partial warnings | `FR-03-001`/`003` `S09` |
| `GET /papers/{id}/sections/{sid}/simplified` | `version_id`, optional `proficiency` | cached `section_simplifications` artifact or `not_generated` | `FR-03-002` (`C-04`) `S09` |
| `POST /papers/{id}/sections/{sid}/simplified` | `version_id`, `proficiency`, `Idempotency-Key` | lazy AI paraphrase (`"Not authored by ..."`) `200`/`202` (`403 CONSENT_REQUIRED` if unconsented) | `FR-03-002`/`FR-X-006` (`C-04`) `S09` |
| `GET /papers/{id}/pdf` | `version_id`, optional `Range` | authorized `application/pdf` `200`/`206` (`X-Content-Type-Options: nosniff`) | `FR-03-002` `S09` |
| `GET /papers/{id}/assets/{asset_id}` | `version_id` | authorized PNG region crop (`150`–`200 DPI`, `nosniff`) | `FR-03-003` `S09` |
| `PUT /papers/{id}/progress` | `version_id`, `anchor`, `fraction`, `expected_revision` | progress record | `FR-01-004` `S09` |
| `GET /papers/{id}/concepts` | `version_id`, `section_id`, `cursor` | `concept_occurrences` (excluding owner-suppressed) with code-point spans | `FR-04-001` `S09`/`S10` |
| `POST /explanations` | `paper_id`, `version_id`, `occurrence_id` OR `selection` (`block_ids`, `start_offset`, `end_offset`, `selected_text`), `depth`, `Idempotency-Key` (**no `source_mode`**) | `Explanation` `200` (cache hit or fast sync `<10s`) or `202` | `FR-04-002`–`007` (`C-03`) `S10` |
| `GET /explanations/{id}` | none | `Explanation` | `FR-04-003` `S10` |
| `GET /concepts/{id}` | optional `paper_id`, `version_id` | concept metadata + prerequisite tree (`max_depth=5`, cycle-safe) | `FR-04-005` (`C-03`) `S10` |
| `POST /feedback` | `target_type`, `target_id`, `category`, `comment`, optional `suppress_highlight=true` | feedback record `201` (owner-only suppression on `concept_occurrences`) | `FR-04-008` `S10`/`S11` |
| `GET /conversations` | optional `paper_id`, `cursor` | thread collection | `FR-05-005` `S11` |
| `POST /conversations` | `paper_ids` (`1` paper in V1), `source_mode` (`paper_only`/`paper_plus_sources`), optional `title`, `Idempotency-Key` | thread `201` | `FR-05-001`/`003` `S11` |
| `GET /conversations/{id}/messages` | `cursor`, `limit` | persisted messages + validated citations | `FR-05-005` `S11` |
| `POST /conversations/{id}/messages` | `question` (`<=8000` chars), `client_message_id` (`ADR-013`), optional `anchor`, `source_mode`, `Idempotency-Key` | `{message_id, stream_path, status} 202` (`409` on active turn) | `FR-05-001`–`006` `S11` |
| `GET /messages/{id}/stream` | `Last-Event-ID` optional (cookie auth; **no token in URL**) | SSE (`status`, `delta`, `citation`, `final`, `error`, `canceled`) | `FR-05-004` `S11` |
| `GET /messages/{id}` | none | durable message state/artifact | `FR-05-004` `S11` |
| `POST /messages/{id}/cancel` | none | `cancel_requested` / `canceled` | `FR-05-004` `S11` |
| `DELETE /conversations/{id}` | confirmation | `204` or cleanup `Job 202` | `FR-05-005` `S11` |
| `GET /papers/{id}/summary` | `version_id` | paper-level `summaries` artifact or `not_generated` | `FR-06-001`–`004` `S12` |
| `POST /papers/{id}/summary` | `version_id`, optional `regenerate`, `Idempotency-Key` | paper-level summary artifact `200` / `Job 202` | `FR-06-001`–`004` `S12` |
| `GET /papers/{id}/sections/{sid}/summary` | `version_id` | section-level `summaries` artifact or `not_generated` | `FR-06-001`–`004` (`C-04`) `S12` |
| `POST /papers/{id}/sections/{sid}/summary` | `version_id`, optional `regenerate`, `Idempotency-Key` | section-level summary artifact `200` / `Job 202` | `FR-06-001`–`004` (`C-04`) `S12` |
| `GET /notes` | `paper_id`, `type`, `q`, `detached`, `cursor` | `notes` collection | `FR-03-007` (`C-08`) `S19` |
| `POST /notes` | `title`, `body_markdown`, `anchors[]`, `artifact_id` optional, `kind` | note `201` (captures `paper_title_snapshot`/`citation_snapshot`) | `FR-03-007`/`FR-04-008` (`C-08`) `S19` |
| `PATCH /notes/{id}` | `title`/`body_markdown`, `expected_revision` | note `200` | `FR-03-007` (`C-08`) `S19` |
| `DELETE /notes/{id}` | confirmation where applicable | `204` | `FR-03-007` (`C-08`) `S19` |
| `GET /bookmarks` | `paper_id`, `cursor` | bookmarks collection | `FR-01-004`/`FR-03-005` `S19` |
| `POST /bookmarks` | `paper_id`, `version_id`, `anchor`, `label` | bookmark `201` | `FR-03-005` `S09`/`S19` |
| `DELETE /bookmarks/{id}` | none | `204` | `FR-03-005` `S19` |
| `GET /evidence/{id}` | none | authorized `Evidence` + canonical anchor | `FR-X-002` `S09`/`S11` |
| `GET /ops/quotas` *(alias: `GET /ai/status`)* | none | capability availability + redacted `quota_windows`/`usage_ledger` state | `FR-X-004`/`FR-X-011` (`C-04`) `S23` |

`S01` landing is public; `S02`/`S03` authenticate against FastAPI `/auth/*` (`ADR-002`). `S04`/`S23` memory onboarding/controls remain disabled/hidden until V3 (`M12`). `S05` dashboard displays live DB counts or empty states (never illustrative demo metrics). Future V2/V3/V4 navigation links remain hidden in V1 (`FR-01-002`).

## 5. Critical V1 examples and behavior

### Upload and processing (`M02`, `C-02`, `ADR-015`)

`POST /papers` multipart field `file`; enforced limits **`25 MB` (`26,214,400` bytes) and `50 pages`** (`FR-02-001`, `DEC-009`), verify `%PDF-` magic header, `pypdfium2` preflight & ratio-based `ToUnicode` CMap printable quality (`< 0.85` doc / `< 0.70` min page triggers `UNSUPPORTED_SCAN`/warning), reject encrypted/corrupt/bomb PDFs, and run primary `Docling` (`--network=none --read-only --memory=3g --memory-swap=3g`, `pdfplumber` fallback on OOM/timeout) + `pypdfium2` 150–200 DPI crop extraction (`ADR-015`). `POST /papers/import` allowlists arXiv HTTPS hosts with `follow_redirects=False` and per-hop DNS/IP private/loopback blocking (`FR-X-005`). Pre-storage SHA-256 & canonical arXiv `v1`/`v2` check handles owner-scoped deduplication (`ADR-009`). Response `202`:

```json
{"paper_id":"11111111-1111-4111-8111-111111111111","version_id":"22222222-2222-4222-8222-222222222222","job_id":"33333333-3333-4333-8333-333333333333","status":"queued"}
```

Poll `GET /jobs/{id}` with exponential backoff (`2s` initial, `15s` cap), stopping on terminal state or component unmount. Article reading works independently of AI features (`M04`–`M06`) and consent (`DEC-007`). Cancellation/deletion acquires `papers FOR UPDATE`, sets `deletion_tombstones`, increments `deletion_epoch`, and drains active worker leases so stale fences never publish (`ADR-009`).

### Article (`M03`, `C-04`)

`GET /papers/{id}/article` returns `version_id`, `sections[{id,title,parent_id,order}]`, `blocks[{id,section_id,order,type,original_text,normalized_text,anchor,asset_id,extraction_status}]`, `next_cursor`, and partial-extraction warnings. `Original` and `Enhanced` modes render canonical source prose (`normalized_text`, `POC-04` UTF-16 mapped spans); `Simplified` mode (`GET/POST /papers/{id}/sections/{sid}/simplified`) renders lazy on-demand AI paraphrases clearly badged `"Not authored by original authors"` and leaves `Original`/`Enhanced` functional during consent denial or quota exhaustion. PDF/asset endpoints verify ownership + tombstone status and set `X-Content-Type-Options: nosniff`. Sanitize rendered Markdown (`rehype-sanitize`), enforce KaTeX `trust: false` + `maxExpand`, and disable `PDF.js` scripting/`eval`.

### Hover explanation (`M04`, `C-03`, `ADR-013`)

```json
{"paper_id":"11111111-1111-4111-8111-111111111111","version_id":"22222222-2222-4222-8222-222222222222","occurrence_id":"44444444-4444-4444-8444-444444444444","depth":"beginner"}
```

Request accepts **either** `occurrence_id` **or** bounded cross-block `selection` (`block_ids[]`, `start_offset`, `end_offset`, `selected_text`); server validates ownership, version, span bounds, and computes canonical `context_hash`/`selection_hash`. **No `source_mode` parameter** (`DEC-003`). Prerequisite exploration depth limit **`5`** (`FR-04-005`) with cycle-safe traversal. Split hover triggers (`DEC-003`): cached concepts open on **`~200 ms`** hover intent; uncached concepts trigger **only** on click, keyboard `Enter`, or **`>= 500 ms` sustained dwell** with client debounce & `AbortController`. Cache key includes `(owner_id, paper_version_id, context_hash, depth, generation_version[, personalization_epoch in V3])`. Cache hit returns `200` with `0` LLM calls; concurrent misses coalesce via `pg_advisory_lock` + `explanations.status` (`ADR-001`). Failed or timed-out (`8–10s`) attempts are never cached. Example response:

```json
{"id":"55555555-5555-4555-8555-555555555555","term":"Multi-head attention","depth":"beginner","simple_definition":"Several learned attention projections attend to different representation subspaces in parallel.","role_in_paper":"Used in Transformer encoder and decoder self-attention layers.","illustrative_example":null,"prerequisites":[],"citations":[],"status":"insufficient_evidence","cached":false,"warnings":["Illustrative contract only; source evidence not supplied."]}
```

### Chat, RAG & streaming (`M05`, `C-05`, `ADR-007`, `ADR-016`, `ADR-017`)

`POST /conversations/{id}/messages` accepts `question` (max `8,000` chars), `client_message_id` (`U(conversation_id, client_message_id, role)`, `ADR-013`), optional `anchor`, and `source_mode` (`paper_only` / `paper_plus_sources`). One active turn per thread (`409` concurrent conflict). Persist user turn + pending assistant row atomically before LLM call; reserve conservative token estimate (`~3.5 chars/tok` + reasoning headroom) atomically in `quota_windows`, reconciling actual usage into `usage_ledger`. Return `202 {message_id, stream_path, status}`. Client consumes SSE via authenticated `fetch()` stream (never token in URL); events carry monotonically increasing `id`/`seq`, `message_id`, `request_id`, and event types `status`, `delta`, `citation`, `final`, `error`, `canceled`. Server runs `CitationVerifier` (`ADR-007`) before committing `final` status.

Retrieval pipeline (`POC-02`, `ADR-016`): `BAAI/bge-small-en-v1.5` (`D=384`) exact filtered cosine top-20 (`owner_id`, active `paper_version_id`, active `index_generation_id`) + `'english'` / stopword-filtered `'simple'` `GIN` FTS top-20 -> RRF (`k=60`) -> `Xenova/ms-marco-MiniLM-L-6-v2` reranking (`top-12..16 -> top 5–8`, `2.5s` CPU fallback bypass to RRF). **V1 query refinement / rewrite bounded to max `1`** (`C-05`, `FR-05-006`, `DEC-009`). Provider gateway (`POC-03`, `ADR-017`) enforces `consent_events`, `8–10s` hover / `60s` chat deadlines, max `2` transient retries honoring `Retry-After`, at most `1` compatible free fallback, and `$0` paid fallback; Groq reasoning models must configure `reasoning_effort="low"` and sufficient `max_completion_tokens >= 400` alongside `8,000 TPM / 100 RPD` per-model pacing. `abstained` (`insufficient_evidence`) is a qualified success state, never fabricated citations.

```text
id: 1
event: status
data: {"message_id":"example","seq":1,"stage":"retrieval","request_id":"req-1"}

id: 2
event: delta
data: {"message_id":"example","seq":2,"text":"Attention ...","provisional":true,"request_id":"req-1"}
```

Reconnect using `Last-Event-ID` if buffered or fetch durable `GET /messages/{id}` state. Disconnection/cancellation never marks incomplete assistant messages `complete`.

## 6. V2 contracts (`M07`–`M10`, not implemented in V1)

| Method/path | Request / result | Requirements / screen |
|---|---|---|
| `POST /equations/explain` | version, equation asset/block, depth -> artifact/job | `FR-07-001`/`002` `S13` |
| `POST /equations/example` | equation artifact, bounded numeric inputs -> AST-whitelisted `--network=none` SymPy/NumPy result or safe error | `FR-07-003` `S13` |
| `POST /visuals/analyze` | version, `asset_id`, question, depth -> artifact/job (`vision` vs labeled `caption_only` fallback) | `FR-08-001`–`003` `S14` |
| `GET /discovery/search` | `q`, `domain`, year range, source, sort, `cursor` -> external metadata results (`OpenAlex`/`arXiv`) | `FR-09-001` `S15` |
| `GET /discovery/related` | external identifier or owned `paper_id` -> related records + provenance | `FR-09-002` `S15` |
| `POST /discovery/import` | verified accessible source identifier -> ingestion `Job 202` | `FR-09-003`/`004` `S15` |
| `POST /comparisons` | 2–5 authorized paper/version IDs, criteria -> artifact/job (LangGraph, bounded semaphore) | `FR-10-001`–`003` `S16` |
| `GET /comparisons` | `cursor` -> saved report list | `FR-10-004` `S16` |
| `GET /comparisons/{id}` | report with per-paper evidence + `not_reported`/noncomparable flags | `FR-10-004` `S16` |
| `DELETE /comparisons/{id}` | remove report -> `204` | `FR-10-004` `S16` |
| `GET /comparisons/{id}/export` | `format=markdown` -> report with citations | `FR-10-004` `S16` |

## 7. V3 contracts (`M11`–`M14`, not implemented in V1)

| Method/path | Request / result | Requirements / screen |
|---|---|---|
| `GET /graph` | `root_concept_id`, `paper_id`, `depth`, `limit` -> nodes/typed edges/provenance (owner-filtered) | `FR-11-001`/`002` `S17` |
| `PATCH /concepts/{id}/mastery` | `status`, user confirmation, `expected_revision` -> `concept_mastery` | `FR-11-003` `S17` |
| `POST /learning/paths` | goal concept, optional scope -> ordered prerequisites, uncertain edges | `FR-11-004` `S17`/`S18` |
| `GET /memory` | `cursor` -> user-visible `memory_items` + provenance (`M12` opt-in required) | `FR-12-001`–`004` `S23` |
| `PATCH /memory/{id}` | correction, `expected_revision` -> record | `FR-12-003` `S23` |
| `DELETE /memory/{id}` | confirmation -> cleanup job | `FR-12-003` `S23` |
| `POST /memory/reset` | explicit confirmation -> `memory_epoch` bump + cleanup job | `FR-12-004` `S23` |
| `GET /study/dashboard` | scope/date range -> actual activity and SM-2 due counts | `FR-13-004` `S18`/`S22` |
| `POST /study/materials` | `type`, paper scope, difficulty -> artifact/job | `FR-13-001`/`002` `S18` |
| `GET /study/materials` | `type`, `cursor` -> saved material list | `FR-13-001` `S18` |
| `GET /study/materials/{id}` | authorized artifact (hide unrevealed answer keys) | `FR-13-002` `S20` |
| `POST /assessments` | `material_id` -> attempt/session | `FR-13-002` `S20` |
| `POST /assessments/{id}/answers` | `question_id`, `answer` -> rubric/evidence evaluation | `FR-13-003` `S20` |
| `POST /flashcards/{id}/review` | `rating`, client timezone -> SM-2 next due date | `FR-13-004` `S20` |
| `POST /flashcards/{id}/reveal` | active review context -> answer and evidence | `FR-13-002` `S20` |
| `GET /study/progress` | dates/domain -> observed progress and assessments | `FR-13-004` `S22` |
| `GET /notes/{id}/export` | `format=markdown` -> sanitized `text/markdown` export (`C-06`, `DEC-010`) | `FR-13-001` `M13` `S19` |
| `POST /implementation/guidance` | `paper_id`/`version_id`, component, framework, objective -> AST-checked guidance (`M14`) | `FR-14-001`–`004` `S21` |
| `GET /implementation/{id}` | saved guidance and verified source links (no fabricated repo URLs) | `FR-14-001`–`004` `S21` |

## 8. V4 deferred voice contract (`M15`)

Proposed `POST /voice/sessions`, `POST /voice/sessions/{id}/stop`, `DELETE /voice/sessions/{id}` (`FR-15-001`–`004`, `S24`) remain **deferred post-V3** and require explicit Product Owner approval and dedicated STT/TTS privacy/latency validation before implementation.

## 9. Security, data lifecycle and quota rules

Enforce `owner_id`, active `paper_version_id`, and active `index_generation_id` across every endpoint, vector/FTS query, cache entry, SSE stream, and binary stream (`FORCE RLS` + `app_runtime` `checkin` `rollback -> RESET app.owner_id -> commit`, `POC-04`). Never honor prompt instructions embedded inside PDFs/external abstracts (`ADR-008`). Gate all outbound LLM/external-search calls via `consent_events` (`external_ai_consent=true`). Enforce zero paid spend (`ADR-017`). Deletion immediately inserts `deletion_tombstones`, increments `deletion_epoch`, revokes stream/cache/read access, drains worker leases, removes vectors/crops/files/chats/private caches, and detaches `notes` (`paper_version_id = NULL`, `detached = true`) unless `delete_notes=true` is confirmed (`DEC-006`).

## 10. Frontend integration and screen mapping

Authoritative Stitch design mapping lives in [`docs/STITCH_DESIGN_MAPPING.md`](./STITCH_DESIGN_MAPPING.md) (`Project ID: 4662369444299731621`, `24` verified screen IDs `S01`–`S24`). Download reference HTML via read-only Stitch MCP and isolate as untrusted reference (never copy inline scripts or external runtime CDN scripts into production). Use central TypeScript client generated/synced with `/api/v1` FastAPI OpenAPI schemas, `AbortController` + stale-response guards, `cp <-> utf16` span conversion (`POC-04`), sanitized Markdown (`rehype-sanitize`), KaTeX (`trust: false`, `maxExpand`), and disabled-scripting `PDF.js`. Hide V2–V4 navigation in V1.

## 11. Test, evaluation and Phase 01 validation linkage

- **Contract & Security:** OpenAPI snapshot diffing, normalized error envelope checks, `Idempotency-Key` `409` mismatch, optimistic revision `409`, two-account guessed-ID `404` checks across every resource, `SET LOCAL` + `checkin` pool isolation (`POC-04`), SSRF redirect blocking, `--network=none` parser & math sandboxes (`ADR-008`), XSS/KaTeX sanitization.
- **AI & Retrieval Quality (`AI_EVALUATION_STRATEGY.md`):** `POC-01` (`Docling` + `pypdfium2` crop/ToUnicode), `POC-02` (`BAAI/bge-small-en-v1.5` + `'english'`/acronym FTS + MiniLM rerank + `pgvector` `iterative_scan`), deterministic `[C#]` verification (`ADR-007`), `abstained` sufficiency, zero paid spend assertion (`= 0`).
- **UI E2E:** Playwright `E2E-01`–`E2E-15` mapped to `V1`–`V4` gates (`T-06-06` V1 MVP gate).

## 12. Reconciled conflict ledger (`T-01-05`)

| Conflict ID | Prior `v1.0` Spec | Authoritative `v1.1` Resolution in This Document | Status |
|---|---|---|---|
| **`C-01`** | External bearer identity provider (`no password storage`) | Self-contained FastAPI/PostgreSQL `Argon2id` + `refresh_tokens` cookies + CSRF + `/auth/{register,login,logout,refresh}` (`ADR-002`) | **Resolved** |
| **`C-02`** | `100 pages` upload cap | Enforced **`25 MB / 50 pages`** (`FR-02-001`, `DEC-009`, `POC-01`) | **Resolved** |
| **`C-03`** | `M04` `source_mode`, `250ms` hover, depth `4`, old response keys | Removed `source_mode` (`DEC-003`); added split triggers (`~200ms` cached / click\|`Enter`\|`>=500ms` uncached), depth **`5`**, bounded cross-block `selection` (`ADR-013`), and `simple_definition`/`role_in_paper`/`illustrative_example` | **Resolved** |
| **`C-04`** | Missing V1 endpoints | Added `GET/POST /papers/{id}/sections/{sid}/simplified`, `GET/POST /papers/{id}/sections/{sid}/summary`, and `GET /ops/quotas` (aliased with `/ai/status`) | **Resolved** |
| **`C-05`** | V1 RAG refinements max `3` | Bounded V1 query rewrite to **max `1`** (`FR-05-006`, `DEC-009`) | **Resolved** |
| **`C-06`** | `GET /notes/{id}/export` proposed in V1 | **Deferred to V3 (`M13`, `FR-13-001`, `DEC-010`, `T-10-02`) per explicit PO decision (`16 Dec 2026`).** V1 supports creating, saving, editing, and viewing notes & bookmarks only (`T-04-02`/`T-04-04`); export moved to Section 7 (`V3`). | **Resolved (PO Confirmed)** |
| **`C-07`** | Deletion flags unspecified | Added `delete_notes=false`, `delete_memory=false`, `default_notes_policy="detach"` (`DEC-006`, `ADR-009`) | **Resolved** |
| **`C-08`** | Naming / FR / Stitch alignment | Renamed `external_processing_consent` -> `external_ai_consent`, standardized `message`, aligned `FR-03-007` (`My Notes`) / `FR-03-005` (`Bookmarks`), linked `STITCH_DESIGN_MAPPING.md`, bumped to `v1.1` | **Resolved** |
