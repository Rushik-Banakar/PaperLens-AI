# PaperLens AI — Implementation Roadmap

**Version:** 1.0 | **Date:** 15 December 2026 | **Status:** Phase 02 Active (`T-02-01` Foundation Passed under `DEC-011`; No Unapproved Feature Code)  
**Authoritative Baseline:** [`docs/PRD.md`](./PRD.md) (v1.1), [`docs/FRD.md`](./FRD.md) (v1.1), [`docs/TECHNICAL_DESIGN.md`](./TECHNICAL_DESIGN.md) (v1.1), [`docs/SYSTEM_ARCHITECTURE.md`](./SYSTEM_ARCHITECTURE.md) (v1.1), [`docs/DATABASE_DESIGN.md`](./DATABASE_DESIGN.md) (v1.1), [`docs/DECISION_LOG.md`](./DECISION_LOG.md) (`DEC-001`–`009`, `ADR-001`–`014`), [`docs/STITCH_DESIGN_MAPPING.md`](./STITCH_DESIGN_MAPPING.md) (v1.0)  
**Contract Reference:** [`docs/PaperLens_AI_API_SPECIFICATION.md`](./PaperLens_AI_API_SPECIFICATION.md) (v1.0 — see Section 6 reconciliation items before Phase 02)

---

## 1. Release-Wise Strategy & Guardrails

PaperLens AI is delivered incrementally across **four releases** so a complete, verified V1 MVP ships independently before adding V2 research intelligence, V3 personalization, or V4 voice:

| Release | Scope Modules | Stitch Screens | Migrations | AI Execution Pattern | Exit Gate Summary |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **V1 — MVP** | **M01–M06**, Shared `FR-X-*` | `S01`–`S12`, `S19` (notes/bookmarks), `S23` (settings/consent/deletion) | Alembic `0001`–`0005` only (36 V1 core tables; zero V2–V4 tables) | Direct async Python services (`ADR-005`), local ONNX embeddings/reranker (`ADR-003`), PostgreSQL `SKIP LOCKED` + `pg_advisory_lock` (`ADR-001`) | `POC-01`–`04` pass; `E2E-01`–`06`, V1 `E2E-11`, `E2E-13`, `E2E-14`, V1 ingestion `E2E-15`; zero paid spend |
| **V2 — Research Intelligence** | **M07–M10** | `S13`–`S16` | V2 incremental migrations (`equation_analyses`, `visual_analyses`, `discovery_*`, `comparisons*`, `graph_thread_registry`) | Selective LangGraph subgraphs for `M09`/`M10` (`ADR-005`), `--network=none` math sandbox (`ADR-008`), per-paper comparison quotas (`ADR-010`) | V1 regression + `E2E-07`, `E2E-08`, `E2E-15` (`M08` vision fallback); AST math sandbox audit |
| **V3 — Personalized Learning** | **M11–M14** | `S17`–`S18`, `S20`–`S22`, V3 extensions on `S10`/`S19`/`S23` | V3 incremental migrations (`seed_concepts*`, `concept_edges*`, `concept_mastery`, `learning_*`, `memory_*`, `flashcards`, `assessments*`, `review_*`, `implementation_guides`, `repository_links`) | Unified `M12` mastery core (`30d` staleness), LangGraph subgraph for `M14`, static `ast.parse()` validation, cycle-safe CTEs | V1–V2 regression + `E2E-09`, `E2E-10`, V3 `E2E-11`, `E2E-15` (`M14` repo injection) |
| **V4 — Future / Deferred** | **M15** | `S24` | Deferred (`voice_sessions`, optional `retained_audio`) | Local STT/TTS spike (`Faster Whisper` / `Piper` candidates) delegating to grounded RAG/personalization services | Separate Product Owner approval, hardware/privacy/mic consent review & `E2E-12` |

### Mandatory Execution Constraints
- **Do not implement all 15 modules simultaneously:** Strictly sequence Phases 01 → 06 for a working V1 MVP before starting V2. Keep unimplemented V2/V3 navigation routes hidden or inactive in V1 (`FR-01-002`, `DEC-008`).
- **Keep M15 (Voice) deferred until V4:** No voice tables, endpoints, or UI routes are created in V1–V3.
- **Keep the architecture lean:** Start with 4 core V1 Docker containers (`web`, slim `api`, `worker`, `postgres`) + `--network=none` sandbox container (`ADR-008`); keep Redis/Valkey, Celery, Supabase Auth, and V2–V4 tables out of V1 (`ADR-001`, `ADR-002`).
- **Zero paid APIs:** Every external model/API call stays within verified free-tier limits; no billing upgrades or paid fallback.

---

## 2. Phase-Wise Development Sequence & Dependencies

```mermaid
flowchart LR
  P01["Phase 01: POC-01..04 & v1.1 API Sync"] --> P02["Phase 02: Foundation & M01 Workspace"]
  P02 --> P03["Phase 03: M02 Ingestion & M04 Base Spans"]
  P03 --> P04["Phase 04: M03 Reader & V1 My Notes"]
  P04 --> P05["Phase 05: M04 Concept Explainer"]
  P05 --> P06["Phase 06: M05 RAG & M06 Summary (V1 Gate)"]
  P06 --> P07["Phase 07: V2 Math & Multimodal (M07-M08)"]
  P06 --> P08["Phase 08: V2 Discovery & Comparison (M09-M10)"]
  P07 --> V2G["V2 Release Gate"]
  P08 --> V2G
  V2G --> P09["Phase 09: V3 Concept Graph & Memory (M11-M12)"]
  P09 --> P10["Phase 10: V3 Study & Code (M13-M14)"]
  P10 --> P11["Phase 11: Final Hardening & Portfolio Release"]
  P11 -. "Separate Owner Approval" .-> P12["Phase 12: V4 Voice Assistant (M15)"]
```

### Phase 01 — POC Validation Spikes & Pre-Foundation Reconciliation (Exit Gate for Code)
No application implementation or Alembic migrations (`0001+`) begin until `POC-01`–`POC-04` and the v1.1 API contract reconciliation pass *(subject to limited PO exception **`DEC-011`** allowing Phase 02 non-LLM foundation work while deferring live Gemini verification of `T-01-03` until LLM integration `T-05-01`/`M08`)*.

**Current Phase 01 Status (`16 December 2026`):** `T-01-01` (**PASSED**), `T-01-02` (**PASSED**), `T-01-03` (**PARTIAL / BLOCKED ON GEMINI — Groq, Ollama & offline guard verified; Gemini deferred per `DEC-011`**), `T-01-04` (**PASSED**), `T-01-05` (**COMPLETED — All conflicts `C-01`–`C-08` resolved per `DEC-010`**).

| Task ID | Dependencies | Scope / Owner | Target Deliverables & Acceptance Criteria | Tests / Proof Required | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **T-01-01** (`POC-01`) | None | Ingestion / Sandbox | Benchmark `Docling` (MIT) vs permissive `pypdfium2`/`pdfplumber` inside `--network=none` WSL2 Docker container (strictly restricting `PyMuPDF` AGPLv3 unless owner accepts AGPLv3). Validate 2-column reading order, `ToUnicode` CMap printable threshold (`FR-02-008`), 150–200 DPI bounding-box crops (`ADR-006`), CPU/RAM on 50-page PDFs (`25 MB` cap). Record chosen default parser and OSS licenses in `DECISION_LOG.md`. | Two-column synthetic/open-licensed benchmark report; `--network=none` sandbox resource profile; zero license blockers. | **PASSED** ([Report](./validation/POC-01_DOCUMENT_INTELLIGENCE.md), `ADR-015`) |
| **T-01-02** (`POC-02`) | None | Retrieval / DB | Benchmark local ONNX (`fastembed`) embedding model candidate **`BAAI/bge-small-en-v1.5`** (384-dim, 512-tok, MIT; `ADR-003`) + lightweight MiniLM cross-encoder reranker vs `350–500` tok section-aware chunks (`50–70` overlap). Compare PostgreSQL `'simple'` vs `'english'` `tsvector` FTS on ML acronyms (`L2`, `RoPE`, `GPT-4`). Measure V1 exact filtered `pgvector` scan latency vs V2 HNSW trigger threshold. Confirm `D=384` before creating `0004_rag_indexing`. | Retrieval `Recall@5`, CPU RAM footprint, single-paper exact scan `<5 ms` verification, cross-encoder latency decision. | **PASSED** ([Report](./validation/POC-02_RETRIEVAL_INTELLIGENCE.md), `ADR-016`) |
| **T-01-03** (`POC-03`) | None | AI Gateway | Inspect live free-tier eligibility, RPM/TPM/RPD caps, vision capability, structured output fidelity, and data-handling policies on the owner's Gemini AI Studio & Groq accounts (plus optional local Ollama hardware check). Validate fail-fast `8–10s` hover timeout (`TDD Sec 9`) and `quota_windows` header reconciliation (`DB-17`). | Smoke-test log (no keys printed), capability registry entries verified for zero paid billing. | **PARTIALLY VERIFIED / GEMINI DEFERRED (`DEC-011`)** *(Do NOT mark passed; Gemini/M08 blocked until verified)* ([Report](./validation/POC-03_LLM_PROVIDERS.md), `ADR-017`) |
| **T-01-04** (`POC-04`) | None | Text Spans & RLS | Prototype deterministic `normalized_text` (NFC Unicode, ligature expansion, line-break de-hyphenation) + Python Unicode code-point <-> JS UTF-16 offset round-trip. Validate SQLAlchemy pooled `SET LOCAL app.owner_id` inside `BEGIN ... COMMIT` + `pool_reset_on_return` across two simulated users (`DATABASE_DESIGN Sec 7`). | Deterministic unit tests proving zero UTF-16 surrogate drift and zero connection-pool tenant bleed. | **PASSED** ([Report](./validation/POC-04_UNICODE_AND_RLS.md), `ADR-018`) |
| **T-01-05** | `T-01-01`..`04` | Architecture / Contracts | Draft v1.1 API addendum or reconcile open contract items noted in [`PaperLens_AI_API_SPECIFICATION.md`](./PaperLens_AI_API_SPECIFICATION.md) against `v1.1` baseline (`POST /auth/*`, `50p` upload limit, no `M04` `source_mode`, split hover timing + max depth `5`, `<=1` V1 RAG rewrite, `GET/POST /papers/{id}/sections/{sid}/simplified`, `GET /ops/quotas`, V1 vs V3 `/notes/{id}/export` decision). | Signed-off API delta checklist ready for FastAPI Pydantic contract generation. | **COMPLETED (`C-01`–`C-08` All Resolved; `DEC-010`)** ([API Spec v1.1](./PaperLens_AI_API_SPECIFICATION.md)) |

---

### Phase 02 — Project Foundation, Self-Contained Auth & M01 Workspace (V1)
**Modules:** `M01` (`FR-01-001`–`FR-01-005`), Shared (`FR-X-001`, `FR-X-004`, `FR-X-006`, `FR-X-007`, `FR-X-009`–`011`)  
**Stitch Screens:** `S01`, `S02`, `S03`, `S04`, `S05` (empty shell), `S06` (empty shell), `S23`  
**Database Entities:** `users`, `refresh_tokens`, `profiles`, `consent_events`, `quota_windows`, `usage_ledger`, `idempotency_records`  
**API Endpoints:** `GET /health`, `POST /auth/register`, `POST /auth/login`, `POST /auth/logout`, `POST /auth/refresh`, `GET/PATCH/DELETE /me`, `GET /me/dashboard` (initial empty workspace shell), `GET /ops/quotas` (`GET /ai/status`)

| Task ID | Deps | Layer | Module / FR | Description & Acceptance Criteria | Required Tests |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **T-02-01** | `T-01-01`..`05` (`DEC-011`) | Infra | Foundation | Scaffold directory layout (`apps/web/`, `backend/`, `evals/`, `infra/`, `tests/e2e/`). Configure 4-container Docker Compose (`web`, slim `api` without parser weights, `worker`, `postgres:16` + `pgvector >=0.8.0`) + `migrator` init container + `--network=none` sandbox definition, loopback port binding, `.env.example`, pinned dependencies/licenses. Acceptance: `docker compose up` boots healthy containers with `GET /health` returning `200` and zero exposed secrets. | Compose smoke test; license scan; health check test. (**PASSED** under `DEC-011`: offline `pytest` `9/9`, `tsc`/`eslint`/`vitest` `2/2`, 4-service Compose healthy, `--network=none` sandbox & `ADR-018` pool verified) |
| **T-02-02** | `T-02-01` | DB | Foundation, `FR-X-001` | Create V1 Alembic migrations `0001_roles_extensions` (`pgvector`, app schema, `migrator`/`app_runtime` `NOBYPASSRLS`/`worker_runtime` roles) and `0002_auth_workspace` (`users`, `refresh_tokens`, `profiles`, `consent_events`, `quota_windows`, `usage_ledger`, `idempotency_records`) + `SET LOCAL app.owner_id` RLS policies. Acceptance: forward/downgrade/upgrade succeed on clean DB; pool hygiene preserves isolation. | Clean DB migration & downgrade test; pooled `SET LOCAL` RLS isolation test. |
| **T-02-03** | `T-02-02` | Backend | `M01`, `FR-01-001`, `FR-X-009`, `FR-X-011` | Implement FastAPI core error envelope (`code`, `message`, `request_id`, `retryable`, `retry_after`), `Idempotency-Key` middleware (`409` on payload mismatch), and self-contained `AuthProvider` (`ADR-002`): Argon2id hashing, `/auth/register`, `/auth/login`, `/auth/logout`, `/auth/refresh` (rotated hashed `refresh_tokens`), `HttpOnly; SameSite=Lax` JWT cookies, CSRF/Origin validation, and `/auth/*` rate limiting. Acceptance: signed-out callers receive `401`; repeated failed logins throttle cleanly; caller-supplied `owner_id` ignored. | Auth unit/integration tests, CSRF rejection, refresh rotation/revocation, login throttle test. |
| **T-02-04** | `T-02-03` | Backend | `M01`, `FR-01-002`, `FR-01-003`, `FR-01-005`, `FR-X-006`, `FR-X-011` | Implement `WorkspaceService`: `GET/PATCH /me` (proficiency + `external_ai_consent` append-only `consent_events`), initial `GET /me/dashboard` workspace contract (zero fabricated stats; populated with live papers in Phase 03), `DELETE /me` (auth/profile wipe; extended with paper/storage cleanup in `T-03-05`), and `GET /ops/quotas` (`FR-X-011` redacted telemetry). Enforce non-disclosing `404` on unauthorized IDs. | Two-account isolation test (`E2E-01` partial); consent append-only audit; redacted quota response check. |
| **T-02-05** | `T-02-01`, `T-02-03` | Frontend | `M01`, `FR-X-007` | Bootstrap Next.js + React + TypeScript + Tailwind theme tokens ported from Stitch `assets/canvas_node_node_14182145310409403413` (`Inter`, `Source Serif 4`, `Source Code Pro`, light-first palette, `lucide-react`, accessible `Button`/`Card`/`Input`/`Tabs`). Implement typed OpenAPI client + Auth screens `S01` (`node_607602047947090902`), `S02` (`node_6319560559635990481`), `S03` (`node_5665453741250473814`), `S04` (`node_10901487469396580304`), and `S23` (`node_5102163491263688281`) with V1 memory controls disabled/hidden. Clear query caches on logout. | Vitest component tests, keyboard/ARIA checks, Playwright auth flow (`S02`–`S04`). |
| **T-02-06** | `T-02-04`, `T-02-05` | Frontend | `M01`, `FR-01-002` | Build `S05: Research Dashboard` (`node_12771572620551816183`) and `S06: Research Library` (`node_15753652733122628793`) empty-state & workspace layout shells wired to `/me` and `/me/dashboard`. **Strict V1 Gating:** hide V2/V3 sidebar routes (`Discover Papers`, `Knowledge Graph`, `Study Center`, `Learning Progress`) and remove `S05` illustrative sample stats. | Empty-state UI checks, V1 nav-gating check, multi-user workspace isolation check (`E2E-01` part). |

---

### Phase 03 — Paper Ingestion Worker, Isolation Sandbox & Term Spans (`M02` + `M04` Base, V1)
**Modules:** `M02` (`FR-02-001`–`FR-02-008`), `M04` (`FR-04-001` zero-LLM base highlights), `M01` (`FR-01-002`, `FR-01-005`), `FR-X-005` / `FR-X-008`  
**Stitch Screens:** `S07`, `S08`, `S05`/`S06` (live papers & deletion)  
**Database Entities:** `papers`, `paper_versions`, `sections`, `blocks`, `assets`, `jobs`, `job_attempts`, `deletion_tombstones`, `embedding_models`, `chunks`, `chunk_spans`, `index_generations`, `embeddings`, and remaining `0005` V1 tables (`concepts`, `concept_occurrences`, `generated_artifacts`, `artifact_sources`, `explanations`, `section_simplifications`, `summaries`, `conversations`, `conversation_papers`, `messages`, `evidence`, `artifact_citations`, `notes`, `bookmarks`, `reading_progress`, `feedback`)  
**API Endpoints:** `GET /papers`, `POST /papers`, `POST /papers/import`, `GET /papers/{id}`, `GET /jobs/{id}`, `POST /jobs/{id}/retry`, `POST /jobs/{id}/cancel`, `DELETE /papers/{id}`, `GET /papers/{id}/deletion-impact`

| Task ID | Deps | Layer | Module / FR | Description & Acceptance Criteria | Required Tests |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **T-03-01** | `T-02-02`, `T-01-02` | DB | `M02`–`M06` | Create remaining V1 Alembic migrations `0003_papers_ingestion`, `0004_rag_indexing` (`vector(384)` per `POC-02`, `chunks` `GIN`), and `0005_concepts_rag_notes` matching `DATABASE_DESIGN.md` Sec 11 exactly (zero V2–V4 or LangGraph checkpoint tables). Enforce `owner_id` composite FKs, `uq_paper_versions_active` (`ADR-012`), partial active-hash uniqueness (`ADR-009`), `UNIQUE NULLS NOT DISTINCT` bookmarks, and active-job uniqueness. | Clean upgrade/downgrade test across `0001`–`0005`; constraint tests (dual active version / cross-owner FK rejected). |
| **T-03-02** | `T-03-01`, `T-02-03` | Backend | `M02`, `FR-02-01`, `FR-02-02`, `FR-X-005` | Implement `POST /papers` (multipart streaming <=`25 MB`, PDF magic signature validation) and `POST /papers/import` (strict `arXiv` HTTPS allowlist, `follow_redirects=False` per-hop DNS/IP private/loopback block). Compute pre-storage SHA-256 + canonical arXiv ID (`v1`/`v2` duplicate handling per `ADR-009`), store bytes under `attempt_id` private key, and atomically enqueue `jobs` (`SKIP LOCKED`) with `Idempotency-Key` protection (`202 Accepted`). | Upload limit (`413`/`415`), SSRF redirect/private-IP denial (`E2E-06`), duplicate upload & v2 update (`E2E-15`), `409` idempotency mismatch. |
| **T-03-03** | `T-03-02`, `T-01-01`, `T-01-04` | Worker / Sandbox | `M02`, `FR-02-04`, `FR-02-05`, `FR-02-08`, `FR-X-005` | Implement `--network=none` parser sandbox runner (`ADR-008`) invoking benchmarked parser with `<=50 pages`, CPU/RAM/time bounds. Detect encrypted, corrupt, scanned/no-text, and garbled-font (`ToUnicode` printable threshold) PDFs (`FR-02-008`). Render mandatory 150–200 DPI PNG page-region crops for figures, split/standard tables, and fallback equations (`ADR-006`). Produce deterministic `normalized_text` (`ArticleBlock` + `sections` + `assets`). | Two-column layout parity test, scanned/garbled disclosure test (`E2E-15`), malformed/bomb PDF safety test (`E2E-06`, `E2E-15`), crop fallback check. |
| **T-03-04** | `T-03-03`, `T-01-02` | Worker / Backend | `M02`, `M04`, `FR-02-03`, `FR-02-06`, `FR-02-07`, `FR-04-001` | Implement `SKIP LOCKED` worker claim, lease renewal, fencing validation, staged section-aware chunking (`350–500` tok, atomic tables/captions), local ONNX embedding batching (`fastembed`), and zero-LLM deterministic lexicon/longest-match `concept_occurrences` extraction anchored via code-point offsets (`FR-04-001`). Implement `papers FOR UPDATE` + `deletion_epoch` atomic publish (`ADR-009`), `GET /jobs/{id}`, `POST /jobs/{id}/retry` (from `failed`/`partial`), and `POST /jobs/{id}/cancel`. | Worker crash/lease recovery, stale-fence non-publish, zero-LLM concept span precision baseline, retry/cancel race tests (`E2E-15`). |
| **T-03-05** | `T-03-04`, `T-02-04` | Backend / Worker | `M01`, `FR-01-002`, `FR-01-005`, `FR-X-008` | Implement `GET /papers` (search/filter/cursor), live `GET /me/dashboard` paper metrics, `GET /papers/{id}/deletion-impact`, `DELETE /papers/{id}`, and full `DELETE /me` cascade using `deletion_tombstones` + `jobs(job_type='cleanup')`. Cleanup worker drains active ingestion leases (`ADR-009`), wipes PDFs, region crops, chunks, embeddings, occurrences, chats, and private explanations, keeping `notes` (`paper_version_id = NULL` + snapshots) detached unless cascade opted in (`DEC-006`). | Delete-during-ingest race test, tombstone access revocation check, detached vs cascade notes test (`E2E-11`), two-user `GET /papers` isolation (`E2E-01`). |
| **T-03-06** | `T-03-05`, `T-02-06` | Frontend | `M01`, `M02`, `FR-01-002`, `FR-01-005`, `FR-02-01`–`003`, `FR-02-07`–`008` | Build `S07: Upload Research Paper` (`node_15975496332771853961`) and `S08: Research Paper Processing Status` (`node_6729902151092646876`), and wire live `GET /papers`, dashboard metrics, and deletion confirmation modal (`S05`/`S06`) with duplicate/new-version prompt, `2s->15s` job status polling (`AbortController`), stage visibility, cancel/retry controls, and scanned/garbled alerts. | Upload-to-ready & deletion Playwright flows (`E2E-01`, `E2E-11`, `E2E-15`). |

---

### Phase 04 — AI-Enhanced Research Reader, Original PDF & V1 Notes (`M03`, V1)
**Modules:** `M03` (`FR-03-001`–`FR-03-007`), `M01` (`FR-01-004`) *(zero external LLM calls required; lazy AI `Simplified` mode activates in Phase 05 `T-05-03`)*  
**Stitch Screens:** `S09`, `S19` (V1 notes/bookmarks)  
**Database Entities:** `sections`, `blocks`, `assets`, `section_simplifications`, `notes`, `bookmarks`, `reading_progress`  
**API Endpoints:** `GET /papers/{id}/article`, `GET /papers/{id}/pdf`, `GET /papers/{id}/assets/{asset_id}`, `PUT /papers/{id}/progress`, `GET/POST /notes`, `PATCH/DELETE /notes/{id}`, `GET/POST/DELETE /bookmarks`

| Task ID | Deps | Layer | Module / FR | Description & Acceptance Criteria | Required Tests |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **T-04-01** | `T-03-04` | Backend | `M03`, `FR-01-004`, `FR-03-001`–`005` | Implement `ReaderService`: `GET /papers/{id}/article` paginated sections/blocks/assets/anchors + partial-extraction warnings, authorized Range `GET /papers/{id}/pdf` and `GET /papers/{id}/assets/{asset_id}` (`X-Content-Type-Options: nosniff`), `PUT /papers/{id}/progress` (optimistic revision check), and `GET/POST/DELETE /bookmarks`. | Authorized asset/PDF range streaming, cross-owner `404` tests, progress fallback anchor test. |
| **T-04-02** | `T-03-05` | Backend | `M03`, `FR-03-05`, `FR-03-007`, `FR-01-005` | Implement V1 `My Notes` CRUD (`GET/POST /notes`, `PATCH/DELETE /notes/{id}`, `FR-03-007`) enforcing strict `owner_id` isolation, anchor storage into canonical `blocks.normalized_text`, and detached snapshot survival when source papers are deleted (`DEC-006`). | Notes CRUD, cross-owner `404` checks, detached snapshot persistence test (`E2E-11`). |
| **T-04-03** | `T-04-01`, `T-02-05` | Frontend | `M03`, `FR-03-001`–`006`, `FR-X-005`, `FR-X-007` | Build `S09: AI-Enhanced Research Reader` (`node_1151429652638764516`): 3-pane collapsible layout (`TOC`, centered `max-w-3xl` article prose, right assistant shell slot), `Original`/`Enhanced` mode switcher (plus `Simplified` unavailable/deferred state until `T-05-03`), TOC jump, `Original` code-point <-> UTF-16 block selection & highlight overlays, sanitized Markdown (`rehype-sanitize`), KaTeX (`trust: false`, `maxExpand`), `PDF.js` modal/view (`isEvalSupported: false`, scripting off) with page jumps, responsive drawers, reading position restore. | 2-column reading & PDF jump E2E (`E2E-02`), XSS/KaTeX sanitization test (`E2E-14` partial), consent-declined offline reader test (`E2E-13` partial), keyboard navigation check. |
| **T-04-04** | `T-04-02`, `T-04-03` | Frontend | `M03`, `FR-03-05`, `FR-03-007`, `FR-01-004` | Build V1 `S19: My Notes and Bookmarks` (`node_5966292161548788709`) + reader drawer integration (`FR-03-07`): search/filter/create/edit/delete notes & bookmarks across owned papers, handle detached notes cleanly after paper deletion (`DEC-006`), keep V3 Markdown AI export hidden/gated per `FR-13-001`. | Notes persistence across reload & after paper deletion (`DEC-006`), offline/quota-zero usability check (`E2E-13`). |

---

### Phase 05 — Model Gateway, Simplified Reader Mode & Signature Concept Explainer (`M04` + `M03` AI, V1)
**Modules:** `M04` (`FR-04-001`–`FR-04-008`), `M03` (`FR-03-002` lazy `Simplified` mode), `FR-X-004`, `FR-X-006`, `FR-X-010`, `FR-X-011`  
**Stitch Screens:** `S10` (within `S09`), `S09` (`Simplified` tab), `S19` (save note)  
**Database Entities:** `explanations`, `section_simplifications`, `generated_artifacts`, `evidence`, `artifact_citations`, `feedback`, `quota_windows`, `usage_ledger`  
**API Endpoints:** `GET /papers/{id}/concepts`, `POST /explanations`, `GET /explanations/{id}`, `GET /concepts/{id}`, `POST /feedback`, `GET/POST /papers/{id}/sections/{sid}/simplified`

| Task ID | Deps | Layer | Module / FR | Description & Acceptance Criteria | Required Tests |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **T-05-01** | `T-02-02`, `T-01-03` | Backend / AI | `FR-X-004`, `FR-X-006`, `FR-X-010` | Build centralized `ModelGateway` & capability registry: verified free Gemini/Groq adapters (+ optional Ollama), `~3.5 chars/tok` estimate + atomic `quota_windows` reservation (`INSERT ... ON CONFLICT DO UPDATE`), provider usage reconciliation into `usage_ledger`, `Retry-After` handling (max 2 transient retries, at most 1 compatible fallback, zero paid fallback), `external_ai_consent` enforcement. | Provider `429` circuit-breaker test (`E2E-05`), zero-paid-fallback audit, usage reconciliation & consent-gate tests (`E2E-13`). |
| **T-05-02** | `T-05-01`, `T-03-04` | Backend | `M04`, `FR-04-001`, `FR-04-003`–`007` | Build `ConceptService`: `GET /papers/{id}/concepts`, `POST /explanations` (`200` cache hit / `202` or completed uncached), `GET /explanations/{id}`, `GET /concepts/{id}`. Enforce server-validated `occurrence_id` or bounded cross-block `selection_hash`, Pydantic compact schema (`<=1` repair, `8–10s` timeout), cache key `(owner_id, paper_version_id, context_hash, depth, generation_version)` without `source_mode` (`DEC-003`), PostgreSQL `pg_advisory_lock` + `status` single-flight coalescing (`ADR-001`), never cache failures, resolve verified evidence citations & depth-5 prerequisite traversal. *(Optional `FR-04-001` bounded context disambiguation gated by consent/quota; base deterministic spans always succeed.)* | Single-flight concurrent miss coalescing test (`E2E-14`), cache hit `0`-LLM-call & `p95 <= 300 ms` test, depth-5 / cycle prerequisite tests, cross-user isolation check (`E2E-03`). |
| **T-05-03** | `T-05-01`, `T-04-03` | Backend + Frontend | `M03`, `FR-03-002`, `FR-X-003`, `FR-X-006` | Implement `GET/POST /papers/{id}/sections/{sid}/simplified` generating lazy on-demand AI paraphrases per `(owner_id, version_id, section_id, proficiency, config_hash)` into `section_simplifications`, enforcing `external_ai_consent` and connecting `S09`'s `Simplified` tab (`Not authored by ...` callout) while keeping `Original`/`Enhanced` functional when quota is zero or consent declined. | Mode isolation test (Original untouched), consent-declined `403`/fallback, lazy cache hit check (`E2E-13`). |
| **T-05-04** | `T-05-02` | Backend | `M04`, `FR-04-008` | Implement `POST /feedback` persisting `feedback` reports (inaccurate highlight/explanation/grade) and owner-scoped `concept_occurrences.suppressed_at` highlight suppression without altering canonical source text or other users' highlights. | Owner-only highlight suppression test; payload redaction in telemetry. |
| **T-05-05** | `T-05-02`, `T-05-04`, `T-04-03` | Frontend | `M04`, `FR-04-002`–`008`, `FR-X-007` | Build `S10: Technical Concept Hover Popup` (`node_15042165961861637902`) integrated into `S09`: **cached** hover intent `~200 ms`, **uncached** trigger strictly on click, `Enter`, or `>=500 ms` sustained dwell with client debounce (`DEC-003`), `AbortController` stale-response guard, `Beginner`/`Intermediate`/`Advanced` depth selector, `Cached`/`Loading`/`Unavailable` states, expandable example, nested prerequisite breadcrumb (`max 5` depth, cycle guard), `Save concept` -> `POST /notes`, `Report issue` -> `POST /feedback`, non-obscuring anchor placement, `Escape`/focus restoration. | Full concept hover/depth/prerequisite/save Playwright flow (`E2E-03`), rapid pointer-sweep & keyboard flow (`Tab`/`Enter`/`Escape`, `E2E-14`), provider-unavailable fallback test (`E2E-05`). |

---

### Phase 06 — Grounded RAG Assistant, Paper Summaries & V1 MVP Gate (`M05`–`M06`, V1)
**Modules:** `M05` (`FR-05-001`–`FR-05-006`), `M06` (`FR-06-001`–`FR-06-004`)  
**Stitch Screens:** `S09` (right assistant sidebar), `S11`, `S12`  
**Database Entities:** `conversations`, `conversation_papers`, `messages`, `evidence`, `artifact_citations`, `generated_artifacts`, `artifact_sources`, `summaries`  
**API Endpoints:** `GET/POST /conversations`, `DELETE /conversations/{id}`, `GET/POST /conversations/{id}/messages`, `GET /messages/{id}/stream`, `GET /messages/{id}`, `POST /messages/{id}/cancel`, `GET/POST /papers/{id}/summary`, `GET/POST /papers/{id}/sections/{sid}/summary`, `GET /evidence/{id}`

| Task ID | Deps | Layer | Module / FR | Description & Acceptance Criteria | Required Tests |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **T-06-01** | `T-03-04` | Backend / AI | `M05`, `FR-05-002`, `FR-X-002` | Build hybrid `Retriever` (exact filtered `pgvector` cosine top-20 + PostgreSQL `tsvector` top-20 scoped strictly by `owner_id`, authorized `paper_version_id`, and active `index_generation` -> RRF fusion -> lightweight local ONNX cross-encoder top 12–20 -> top 5–8 budget; bypass reranker gracefully on CPU budget overrun) + `GET /evidence/{id}` authorized anchor inspection. | Retrieval `Recall@5` offline check (`POC-02` alignment), cross-owner retrieval prevention, reranker bypass fallback test. |
| **T-06-02** | `T-06-01`, `T-05-01` | Backend | `M05`, `FR-05-003`, `DEC-004` | Build `AcademicSourceAdapter` for V1 `paper_plus_trusted_sources` mode: owner's other indexed library papers + rate-limited public `arXiv` (`<=1 req/3s`) & `OpenAlex` abstract lookup (`evidence_kind='external'`), consent-gated (`FR-X-006`), cleanly distinguished from full-text paper evidence. | Rate-limit queue test, external vs library provenance separation, consent-declined zero-egress check (`E2E-13`). |
| **T-06-03** | `T-06-01`, `T-06-02` | Backend / AI | `M05`, `FR-05-001`, `FR-05-004`–`006`, `ADR-007` | Build `RagService`: `conversations` / `messages` persistence keyed by `(conversation_id, client_message_id, role)` (`ADR-013`), `409` concurrent active-turn guard, at most **1** V1 query rewrite (`FR-05-006`), bounded history window, `60s` deadline, fetch-compatible SSE stream (`status`/`delta`/`citation`/`final`/`error`/`canceled` with monotonic `seq`), **deterministic zero-LLM `[C#]` validator** (`ADR-007`), abstention (`abstained`), `POST /messages/{id}/cancel`, `DELETE /conversations/{id}`. | Deterministic `[C#]` strip/resolve test, unanswerable abstention test (`E2E-04`), disconnect/incomplete/retry idempotency, prompt-injection PDF resistance (`E2E-06`). |
| **T-06-04** | `T-06-01`, `T-05-01` | Backend / AI | `M06`, `FR-06-001`–`004` | Build `SummaryService` (`GET/POST /papers/{id}/summary`, `/sections/{sid}/summary`): strictly lazy on-demand map-reduce (`<=3,500–4,000` input tokens/call), strict `not_reported` handling for missing fields, numeric metric/dataset/split preservation, distinction between author-stated limitations vs AI observations, versioned caching & regeneration. | Long 50-page TPM chunking test, missing-field `not_reported` test, cached summary during quota-zero (`E2E-04`, `E2E-05`). |
| **T-06-05** | `T-06-03`, `T-06-04`, `T-04-03` | Frontend | `M05`, `M06` | Wire `S09` right assistant panel (`Paper Only` / `Paper + Sources` toggle, `Stop Generation`, evidence links, follow-ups), build `S11: Expanded Research AI Assistant` (`node_16263326823549738926`) with fetch-based SSE parser (no token in URL), `Last-Event-ID`/state recovery, thread history/delete, and build `S12: Research Paper Summary` (`node_3854442989515076853`) with lazy Generate/Regenerate, section tabs, and citation jumps. | Citation click-to-source E2E (`E2E-04`), cancel mid-stream UI test, `429` input-preservation test (`E2E-05`). |
| **T-06-06** | `T-06-05`, `T-05-05`, `T-03-06` | QA / Release | **V1 MVP Gate** | Execute full **V1 Release Gate**: all V1 P0 unit, integration, security, and Tier-1 offline AI CI gates + Playwright `E2E-01`–`E2E-06`, V1 `E2E-11`, `E2E-13`, `E2E-14`, and V1 ingestion cases in `E2E-15`. Verify unimplemented V2/V3 nav routes remain hidden (`FR-01-002`) and paid spend = `0`. | Recorded V1 release evidence dossier; zero unresolved Critical/High security defects. |

---

### Phase 07 — V2 Math Intelligence & Multimodal Analysis (`M07`–`M08`, V2)
**Modules:** `M07` (`FR-07-001`–`003`), `M08` (`FR-08-001`–`003`) | **Stitch Screens:** `S13`, `S14`  
**Database Entities:** `equation_analyses`, `visual_analyses` | **API Endpoints:** `POST /equations/explain`, `POST /equations/example`, `POST /visuals/analyze`

| Task ID | Deps | Layer | Module / FR | Description & Acceptance Criteria | Required Tests |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **T-07-01** | `T-06-06` | DB / Sandbox | `M07`, `M08`, `ADR-008` | Apply V2 Alembic migration Part 1 (`equation_analyses`, `visual_analyses`). Implement AST-whitelisted SymPy / bounded NumPy `MathSandboxRunner` inside `--network=none` sandbox container with strict CPU/RAM/timeout and zero `eval`/`exec`/`import`/`open`. | Sandbox RCE escape tests (`__import__`, `eval`, attribute traversal rejected), timeout enforcement test. |
| **T-07-02** | `T-07-01` | Backend / AI + Frontend | `M07`, `FR-07-001`–`003` | Implement `MathService` (`POST /equations/explain`, `POST /equations/example`: LaTeX/crop resolution, optional `M08` vision-to-LaTeX, symbol mapping, justified derivation marking skipped steps/assumptions, reproducible sandboxed numerical example) + `S13: Mathematical Equation Explorer` (`node_4187153954026183553`). | Derivation honesty test, numeric example reproducibility test (`E2E-07`). |
| **T-07-03** | `T-07-01` | Backend / AI + Frontend | `M08`, `FR-08-001`–`003` | Implement `VisionService` (`POST /visuals/analyze`: consented lazy 150–200 DPI crop vision analysis + caption/surrounding text synthesis, owner-scoped caching, caption-only labeled fallback when vision unavailable or unconsented, unreadable-label disclosure) + `S14: Figure and Architecture Explorer` (`node_2865423438267127419`). | Vision-unavailable caption fallback (`E2E-15`), unreadable diagram disclosure, visual QA flow (`E2E-07`). |

---

### Phase 08 — V2 Discovery, Multi-Paper Comparison & LangGraph Subgraphs (`M09`–`M10`, V2 Gate)
**Modules:** `M09` (`FR-09-001`–`004`), `M10` (`FR-10-001`–`004`) | **Stitch Screens:** `S15`, `S16`  
**Database Entities:** `discovery_runs`, `discovery_results`, `research_cache_entries`, `comparisons`, `comparison_papers`, `graph_thread_registry`  
**API Endpoints:** `GET /discovery/search`, `GET /discovery/related`, `POST /discovery/import`, `POST/GET/DELETE /comparisons`, `GET /comparisons/{id}/export`

| Task ID | Deps | Layer | Module / FR | Description & Acceptance Criteria | Required Tests |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **T-08-01** | `T-07-01`, `T-01-02` | DB / Retrieval | `M09`, `M10`, `V2` | Apply V2 Alembic migration Part 2 (`discovery_runs`, `discovery_results`, `research_cache_entries`, `comparisons`, `comparison_papers`, `graph_thread_registry`) + benchmark/add `pgvector >=0.8.0` HNSW (`hnsw.iterative_scan`) for multi-paper retrieval scaling (`ADR-003`). | Multi-paper filtered HNSW recall & migration upgrade/downgrade test. |
| **T-08-02** | `T-08-01`, `T-06-02` | Backend / AI + Frontend | `M09`, `FR-09-001`–`004` | Expand `AcademicSourceAdapter` + LangGraph research workflow (`<=3` bounded tool calls) for `GET /discovery/search`, `GET /discovery/related`, `POST /discovery/import`: per-provider queues (`arXiv <=1 req/3s`, `OpenAlex`/`Crossref` polite pools, `Semantic Scholar` free key), DOI/arXiv deduplication, verified citation vs semantic similarity labeling, no paywall bypass, explicit `M02` import. Build `S15: Research Paper Discovery` (`node_15029379594186383007`) & unlock Discover nav route. | Provider throttle fallback test, deduplication test, unverified link rejection, discover+import Playwright (`E2E-08` part). |
| **T-08-03** | `T-08-01`, `T-06-03`, `T-06-04` | Backend / AI + Frontend | `M10`, `FR-10-001`–`004`, `ADR-010` | Implement `ComparisonService` + LangGraph comparison subgraph (`POST/GET/DELETE /comparisons`, `GET /comparisons/{id}/export` + multi-paper `conversations` scope for 2–5 papers): independent per-paper retrieval quotas (`k_per_paper`), SQL ownership validation, `<=1–2` concurrent remote LLM semaphore, structured method/dataset/metric/conflict/chronology comparison, benchmark incompatibility flags, `artifact_sources` invalidation on paper deletion. Build `S16: Multi-Paper Research Comparison` (`node_2749305536608582461`). | Cross-paper quota isolation, incompatible benchmark flagging, paper deletion invalidation (`FR-10-004`), `E2E-08`. |
| **T-08-04** | `T-07-02`, `T-07-03`, `T-08-02`, `T-08-03` | QA / Release | **V2 Release Gate** | Execute **V2 Release Gate**: full V1 regression suite + `M07`–`M10` unit/integration tests + `E2E-07`, `E2E-08`, and `M08` fallback in `E2E-15`. | V2 verification dossier; zero unresolved Critical/High defects. |

---

### Phase 09 — V3 Adaptive Concept Knowledge Graph & Personalized Learning Memory (`M11`–`M12`, V3)
**Modules:** `M11` (`FR-11-001`–`004`), `M12` (`FR-12-001`–`004`) | **Stitch Screens:** `S17`, V3 extensions on `S04`/`S10`/`S23`  
**Database Entities:** `seed_concepts`, `seed_concept_edges`, `concept_edges`, `edge_evidence`, `concept_mastery`, `learning_events`, `learning_paths`, `learning_path_steps`, `memory_items`, `memory_sources`, `memory_events`  
**API Endpoints:** `GET /graph`, `PATCH /concepts/{id}/mastery`, `POST /learning/paths`, `GET/PATCH/DELETE /memory`, `POST /memory/reset`

| Task ID | Deps | Layer | Module / FR | Description & Acceptance Criteria | Required Tests |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **T-09-01** | `T-08-04` | DB | `M11`, `M12` | Apply V3 Alembic migration Part 1 (`seed_concepts`, `seed_concept_edges`, `concept_edges`, `edge_evidence`, `concept_mastery`, `learning_events`, `learning_paths`, `learning_path_steps`, `memory_items`, `memory_sources`, `memory_events`) + deterministic seed AI/ML taxonomy loader (`ADR-014`). Enforce `owner_id` isolation on private edges/mastery/memory and `no self-loops` checks. | Clean V3 migration test; seed taxonomy load idempotency; cross-owner graph edge isolation test. |
| **T-09-02** | `T-09-01`, `T-05-02` | Backend + Frontend | `M12`, `FR-12-001`–`004` | Implement `LearningMemoryService` (`GET/PATCH/DELETE /memory`, `POST /memory/reset`, `profiles.memory_enabled`/`memory_epoch`): single mastery store mapping `{unknown, learning, understood}` + confidence + `30d` staleness cutoff -> `{beginner, intermediate, advanced}` depth default (explicit override always wins); strict write-guards rejecting automatic ingestion/repo-tool writes; memory reset clears `concept_mastery`/`memory_items`/`learning_events` and personalized explanation caches (`personalization_epoch`). Wire V3 memory controls in `S23` (`node_5102163491263688281`) and `S04` (`node_10901487469396580304`), and wire `M12` adaptation into `M04` `S10`. | Opt-out write-block test, `30d` staleness fallback, ingestion prompt-injection write block, full reset test (`E2E-09`, `E2E-11`). |
| **T-09-03** | `T-09-01`, `T-09-02` | Backend + Frontend | `M11`, `FR-11-001`–`004` | Implement `ConceptGraphService` (`GET /graph`, `PATCH /concepts/{id}/mastery`, `POST /learning/paths`): cycle-safe bounded CTE neighborhood queries merging read-only public seed taxonomy with owner-isolated private nodes/edges; AI-suggested vs verified provenance labeling; manual mastery sync with `M12`. Build React Flow `S17: Adaptive Concept Knowledge Graph` (`node_7067719852324786975`) & unlock Knowledge Graph nav route. | Cyclic prerequisite path test (no infinite recursion), cross-user private concept leak test (`FR-11-001`), UI graph interaction (`E2E-09`). |

---

### Phase 10 — V3 Study Companion, Research-to-Implementation & V3 Release Gate (`M13`–`M14`, V3)
**Modules:** `M13` (`FR-13-001`–`004`), `M14` (`FR-14-001`–`004`) | **Stitch Screens:** `S18`, `S19` (V3 export), `S20`, `S21`, `S22`, V3 `S05` stats/nav  
**Database Entities:** `flashcards`, `assessments`, `assessment_questions`, `assessment_attempts`, `attempt_answers`, `review_schedule`, `review_events`, `implementation_guides`, `repository_links`  
**API Endpoints:** `POST/GET /study/materials`, `GET /study/materials/{id}`, `POST /assessments`, `POST /assessments/{id}/answers`, `POST /flashcards/{id}/review`, `/reveal`, `GET /study/dashboard`, `GET /study/progress`, `GET /notes/{id}/export`, `POST /implementation/guidance`, `GET /implementation/{id}`

| Task ID | Deps | Layer | Module / FR | Description & Acceptance Criteria | Required Tests |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **T-10-01** | `T-09-01` | DB | `M13`, `M14` | Apply V3 Alembic migration Part 2 (`flashcards`, `assessments`, `assessment_questions`, `assessment_attempts`, `attempt_answers`, `review_schedule`, `review_events`, `implementation_guides`, `repository_links`). | Migration clean upgrade/downgrade test. |
| **T-10-02** | `T-10-01`, `T-09-02`, `T-04-04` | Backend / AI + Frontend | `M13`, `FR-13-001`–`004` | Implement `StudyService` & endpoints (`/study/*`, `/assessments/*`, `/flashcards/*`, `GET /notes/{id}/export`): grounded notes/flashcards/quizzes (hiding answer keys before submission/reveal), deterministic MCQ/cloze grading + rubric evaluation with user grading correction, timezone-aware SM-2 spaced repetition, validated assessment emission to `M12` `learning_events`, portable sanitized Markdown export. Build `S18: Study Center` (`node_17337659718496643575`), `S20: Flashcards and Assessments` (`node_9542098805968726815`), `S22: Learning Progress Dashboard` (`node_16278223656453544192`), V3 `S19` export, and unlock V3 nav routes/stats on `S05`. | Hidden answer-key security check, SM-2 due date calculation test, Markdown citation export fidelity, `E2E-09`. |
| **T-10-03** | `T-10-01`, `T-08-03`, `T-07-02` | Backend / AI + Frontend | `M14`, `FR-14-001`–`004` | Implement `ImplementationService` + LangGraph subgraph (`POST /implementation/guidance`, `GET /implementation/{id}`): algorithm breakdown, pseudocode, PyTorch tensor-shape snippets verified statically via **non-executing `ast.parse()`**, verified official repository discovery via paper links + GitHub Search API (strict README byte limit + prompt-injection delimiter guards), validation experiment roadmap; explicit `illustrative` labeling, zero arbitrary execution. Build `S21: Research-to-Code Workspace` (`node_9065377571073927200`). | Static `ast.parse()` error-catch test, untrusted GitHub README injection test (`E2E-15`), zero invented URL check (`E2E-10`). |
| **T-10-04** | `T-09-03`, `T-10-02`, `T-10-03` | QA / Release | **V3 Release Gate** | Execute **V3 Release Gate**: full V1–V2 regression + `M11`–`M14` unit/integration + `E2E-09`, `E2E-10`, full `E2E-11`, and `M14` check in `E2E-15`. | V3 acceptance dossier; zero unresolved Critical/High defects. |

---

### Phase 11 — Final System Hardening & Portfolio Release Gate (Cross-Cutting `FR-X-*`)
| Task ID | Deps | Scope | Deliverables & Acceptance Criteria | Required Tests |
| :--- | :--- | :--- | :--- | :--- |
| **T-11-01** | `T-10-04` | Security & Lifecycle | Full two-tenant penetration audit across all V1–V3 APIs/vectors/assets/jobs/SSE/graph; XSS/CSP/KaTeX/PDF.js/SSRF/RCE/prompt-injection adversarial suite; backup/restore tombstone replay test (`deletion_tombstones`); `24h` physical cleanup SLA verification under healthy worker. | Zero Critical/High security defects; all adversarial suites green. |
| **T-11-02** | `T-10-04` | AI Evaluation Audit | Execute full **Tier-2 Milestone Evaluation** on frozen public open-licensed arXiv manifest (`evals/manifest.json`) per [`docs/AI_EVALUATION_STRATEGY.md`](./AI_EVALUATION_STRATEGY.md); record sample size, hardware, models, and measured vs target metrics cleanly without fabrication. | Recorded eval report; paid spend = `0`; all V1–V3 thresholds evaluated honestly. |
| **T-11-03** | `T-11-01`, `T-11-02` | DevOps & Usability | Clean fresh-clone Docker Compose rehearsal (`migrator` -> `web`/`api`/`worker`/`postgres`), CI workflow green, final docs/CHANGELOG reconciliation, small usability/comprehension pilot (`PRD Sec 10`). | Reproducible cold boot pass; portfolio release sign-off. |

---

### Phase 12 — Voice Research Assistant (`V4 — Future / Deferred`, `M15`)
**Status:** **Deferred (`PRD Sec 4–5`, `FRD FR-15-001`–`004`).** Do not begin until V1–V3 pass and the Product Owner explicitly approves V4.

| Task ID | Deps | Layer | Module / FR | Scope & Exit Gate |
| :--- | :--- | :--- | :--- | :--- |
| **T-12-01** | `T-11-03` + Owner Approval | Research Spike | `M15` | Evaluate local STT/TTS candidates (`Faster Whisper` / `Piper`), hardware CPU/RAM budget, license compliance, transport latency, explicit mic/audio retention privacy contract (`no retention by default`). |
| **T-12-02** | `T-12-01` | Full-Stack | `M15`, `S24` (`node_2508506420383765588`) | Add V4 migration (`voice_sessions`, optional `retained_audio`), voice endpoints (`POST/DELETE /voice/sessions`, `/stop`) delegating strictly to `RagService`/`LearningMemoryService`, interruption/barge-in + text fallback UI (`S24`), and pass **`E2E-12`**. |

---

## 3. Functional Requirement Traceability Matrix (FR -> Implementation Tasks)

| Requirement Group | Covered Implementation Tasks |
| :--- | :--- |
| **`FR-X-001`–`FR-X-011` (Shared)** | `T-02-01`..`T-02-05`, `T-03-02`, `T-03-03`, `T-03-05`, `T-04-03`, `T-05-01`, `T-05-03`, `T-06-03`, `T-06-06`, `T-11-01` |
| **`FR-01-001`–`005` (`M01`)** | `T-02-02`–`T-02-06`, `T-03-05`, `T-03-06`, `T-04-01`, `T-04-02`, `T-04-04` |
| **`FR-02-001`–`008` (`M02`)** | `T-01-01`, `T-01-02`, `T-03-01`–`T-03-06` |
| **`FR-03-001`–`007` (`M03`)** | `T-01-04`, `T-03-01`, `T-04-01`–`T-04-04`, `T-05-03` |
| **`FR-04-001`–`008` (`M04`)** | `T-01-04`, `T-03-04`, `T-05-01`, `T-05-02`, `T-05-04`, `T-05-05` |
| **`FR-05-001`–`006` (`M05`)** | `T-01-02`, `T-06-01`–`T-06-03`, `T-06-05` |
| **`FR-06-001`–`004` (`M06`)** | `T-06-04`, `T-06-05` |
| **`FR-07-001`–`003` (`M07`)** | `T-07-01`, `T-07-02` |
| **`FR-08-001`–`003` (`M08`)** | `T-07-01`, `T-07-03` |
| **`FR-09-001`–`004` (`M09`)** | `T-08-01`, `T-08-02` |
| **`FR-10-001`–`004` (`M10`)** | `T-08-01`, `T-08-03` |
| **`FR-11-001`–`004` (`M11`)** | `T-09-01`, `T-09-03` |
| **`FR-12-001`–`004` (`M12`)** | `T-09-01`, `T-09-02` |
| **`FR-13-001`–`004` (`M13`)** | `T-10-01`, `T-10-02` |
| **`FR-14-001`–`004` (`M14`)** | `T-10-01`, `T-10-03` |
| **`FR-15-001`–`004` (`M15`, Deferred)** | `T-12-01`, `T-12-02` |

---

## 4. Module & Task Testing Matrix

| Layer | Mandatory Verification Scope |
| :--- | :--- |
| **Unit** | Normalized text + UTF-16 offset mapping (`T-01-04`), span overlap resolution, cache keys, Pydantic compact schemas, `quota_windows` estimation, zero-LLM `[C#]` validator, `M07` AST whitelist, SM-2 due scheduler, state-machine transitions. |
| **Integration** | PostgreSQL `SET LOCAL` RLS pool hygiene, `SKIP LOCKED` worker lease/fence recovery, `pg_advisory_lock` coalescing, pre-storage SHA-256 deduplication, SSRF redirect blocking, `--network=none` parser & math sandboxes, deletion tombstones + detached `notes`, SSE reconnect/cancel, `429` provider stubs. |
| **Browser E2E (Playwright)** | `E2E-01`–`E2E-15` mapped strictly to each release gate (`T-06-06` V1, `T-08-04` V2, `T-10-04` V3, `T-12-02` V4), Stitch UI fidelity comparison via safe HTML render, keyboard-only accessibility (`Tab`/`Enter`/`Escape`), responsive collapse. |
| **AI Evaluation** | Automated Tier-1 offline CI checks on synthetic fixtures + Tier-2 milestone audits per [`docs/AI_EVALUATION_STRATEGY.md`](./AI_EVALUATION_STRATEGY.md). |

---

## 5. Definition of Done (Task & Release Level)

A task (`T-*`) or release (`V1`–`V4`) is **Done** only when:
1. All mapped `FR-*` acceptance criteria execute cleanly against real backend persistence (no mocked backend success or hardcoded demo stats in production paths).
2. Unit, integration, regression, and applicable Playwright `E2E-*` checks pass **after the final edit**, with recorded output and zero relaxed/skipped assertions.
3. Tenant isolation (`owner_id`), consent checks (`FR-X-006`), input sanitization (`FR-X-005`), and zero paid API spend (`= 0`) hold with zero unresolved Critical or High findings.
4. Error, partial-extraction, empty, loading, canceled, and quota-exhausted states are visibly handled cleanly.
5. Referenced docs (`DECISION_LOG.md`, OpenAPI, tracker) reflect actual implemented behavior without unverified metric claims.

---

## 6. Reconciled Contract Status Before Phase 02 (`PaperLens_AI_API_SPECIFICATION.md` v1.1)

Conflicts `C-01`–`C-08` have been reconciled in [`docs/PaperLens_AI_API_SPECIFICATION.md`](./PaperLens_AI_API_SPECIFICATION.md) (`v1.1`, `T-01-05`), preserving finalized `v1.1` product scope:
1. **Auth Model (`C-01` — Resolved):** Self-contained FastAPI/PostgreSQL Argon2id cookie/JWT + CSRF + `POST /auth/register`, `/login`, `/logout`, `/refresh` (`ADR-002`).
2. **V1 Upload Cap (`C-02` — Resolved):** **`25 MB` / `50 pages`** (`FR-02-001`, `DEC-009`, `POC-01`).
3. **`M04` Hover Schema & Limits (`C-03` — Resolved):** Removed `source_mode`; added `~200 ms` cached / click|`Enter`|`>=500 ms` dwell split triggers, depth **`5`**, cross-block selection (`ADR-013`), and `simple_definition`/`role_in_paper`/`illustrative_example`.
4. **Missing V1 Endpoints (`C-04` — Resolved):** Added `GET/POST /papers/{id}/sections/{sid}/simplified`, `GET/POST /papers/{id}/sections/{sid}/summary`, and `GET /ops/quotas` (`FR-X-011`, aliased with `/ai/status`).
5. **V1 RAG Refinements (`C-05` — Resolved):** Bounded V1 query rewrite to **at most `1`** (`FR-05-006`, `DEC-009`).
6. **V1 vs V3 Note Export (`C-06` — Resolved per PO Decision `DEC-010`):** Markdown note export (`GET /notes/{id}/export`) stays deferred until **V3 (`M13`, `FR-13-001`, `T-10-02`)**; V1 (`M03`, `T-04-02`/`T-04-04`, `S19`) supports creating, saving, editing, and viewing notes and bookmarks only.
7. **Deletion Contract (`C-07` — Resolved):** Aligned `DELETE /papers/{id}` (`delete_notes=false`, `delete_memory=false`) and `GET /papers/{id}/deletion-impact` with `DEC-006` detached `notes` snapshots and `ADR-009` tombstones.
8. **Naming & Stitch Alignment (`C-08` — Resolved):** Aligned `external_ai_consent`, `message`, `FR-03-007` (`My Notes`) / `FR-03-005` (`Bookmarks`), and linked `docs/STITCH_DESIGN_MAPPING.md`.
