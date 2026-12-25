# PaperLens AI — System Architecture (HLD & LLD)

**Version:** 1.1 | **Date:** 15 December 2026 | **Status:** Approved HLD/LLD baseline (v1.1) — POC-01..04 pending before Database Design  
**Parents:** `docs/PRD.md` v1.1, `docs/FRD.md` v1.1, `docs/TECHNICAL_DESIGN.md` v1.1, `docs/DECISION_LOG.md` (`DEC-001`–`009`, `ADR-001`–`011`). Scope M01–M14, M15 deferred. This document refines the TDD; it does not override functional requirements or authorize implementation.

## 1. Architectural drivers

- Interactive article-first reader with faithful original content and explicit AI interpretations.
- Contextual hover explanations with zero model calls on cache hits; accessible keyboard/touch equivalent.
- Evidence-grounded RAG, trusted external knowledge and progressively introduced agentic workflows.
- Tenant isolation, consent, deletion, bounded execution, local-first development and zero paid API expenditure.
- Modular monolith plus separate worker process; avoid microservices until measured need. All thresholds are proposed, not achieved.

## 2. HLD: system context and runtime boundaries

```mermaid
flowchart LR
 U[Research learner] --> WEB[Next.js web]
 WEB --> API[FastAPI modular monolith + AuthProvider]
 API --> DB[(PostgreSQL + pgvector + SKIP LOCKED queue)]
 DB --> WORK[Ingestion / cleanup worker]
 API --> FILE[(Private document volume)]
 WORK --> FILE
 WORK --> SANDBOX[Network-isolated parser / math sandbox]
 API --> AI[AI modules in API process]
 AI --> LOCAL[Local ONNX embeddings and reranker]
 WORK --> LOCAL
 AI --> GW[Consent-gated model gateway]
 GW --> CLOUD[Eligible free Gemini or Groq]
 GW --> OLLAMA[Optional local Ollama]
 AI --> EXT[Allowlisted academic sources]
 API --> OBS[Redacted local usage_ledger and metrics]
 WORK --> OBS
```

The AI layer is a logical module (with heavy PDF layout models strictly excluded from the slim `API` process; `ADR-004`). PostgreSQL is the single authoritative store for state, job queues (`SKIP LOCKED`), advisory single-flight locks (`pg_advisory_lock`), and validated caches (`ADR-001`); Redis/Valkey and Celery are deferred. Self-contained JWT/HTTP-only cookie authentication lives inside `API` behind an `AuthProvider` interface (`DEC-002`, `ADR-002`). External inference and academic endpoints cross a trust boundary and are gated by explicit user consent (`FR-X-006`). No browser access to model keys, SQL, or private storage. Local model availability remains conditional on `POC-01`–`POC-03`.

## 3. HLD: module ownership and interfaces

| Module | Owner/service | Consumes | Produces | Release |
|---|---|---|---|---|
| M01 | WorkspaceService + AuthProvider | verified credentials / session | profile, proficiency, consent, library, progress | V1 |
| M02 | IngestionService / worker | PDF or approved arXiv URL | version, normalized blocks, region crops, chunks/index | V1 |
| M03 | ReaderService / NotesService | published article version | typed blocks, TOC, anchors, lazy Simplified, V1 My Notes | V1 |
| M04 | ConceptService | occurrence or bounded selection, depth | explanation, prerequisites, citations, FeedbackReport | V1 |
| M05 | RagService | scoped thread, question, source mode | streamed answer, verified `[C#]` citations | V1 |
| M06 | SummaryService | paper sections, evidence | lazy structured summary & section summaries | V1 |
| M07 | MathService | equation crop/text | variable map, AST-sandboxed SymPy/NumPy checks | V2 |
| M08 | VisionService | authorized region crop | lazy grounded figure/table explanation | V2 |
| M09 | DiscoveryService | search intent, rate-limited sources | attributed paper candidates (arXiv/OpenAlex/S2) | V2 |
| M10 | ComparisonService | authorized paper set (2–5) | per-paper balanced evidence matrix, caveats | V2 |
| M11 | ConceptGraphService | seed taxonomy + private validated concepts | owner-isolated nodes, edges, cycle-safe paths | V3 |
| M12 | LearningMemoryService | opt-in, confirmed learning events | unified mastery state (`30d` staleness) & profile | V3 |
| M13 | StudyService | V1 notes, evidence, learning profile | structured notes, quiz/SM-2, feedback, Markdown export | V3 |
| M14 | ImplementationService | paper evidence, user request | `ast.parse`-checked code examples, verified repos | V3 |
| M15 | Voice adapter | speech, current reading context | audio + cited text | V4 deferred |
| Cross | QuotaTelemetryService | gateway usage, feedback, rate limits | `usage_ledger`, `GET /ops/quotas` (`FR-X-011`) | V1 |

Dependencies: M01 supplies identity to all private operations; M02 precedes M03–M08; M04/M05 support M11–M14; M09 can discover before import; M10 uses M05/M06 evidence contracts. M12 is optional context, never a prerequisite for reading or Q&A. M15 delegates to existing services, not a separate source of truth.

## 4. HLD: deployment topology

```mermaid
flowchart TB
 subgraph HOST[Developer workstation / Docker Compose]
 B[Browser] --> W[web container]
 B --> A[api container - slim]
 W --> A
 A --> P[(postgres private network)]
 A --> V[(private file volume)]
 C[worker container - SKIP LOCKED] --> P
 C --> V
 C --> X[sandbox container --network=none]
 end
 A --> E[Approved inference and research APIs]
```

Bind exposed development ports to loopback; `postgres` remains on a private internal Docker network. Core V1 runs 4 containers (`web`, slim `api`, `worker`, `postgres`) plus an isolated `--network=none` `sandbox` boundary (`ADR-008`) for hostile PDF parsing (`M02`) and SymPy/NumPy verification (`M07`) with zero DB/API credentials and strict CPU/RAM/time limits. Outbound calls to `arXiv`/`OpenAlex`/LLM APIs occur only from authorized `api` / URL-fetch boundary services (never inside `sandbox`, and never downloading inside an untrusted parser). Start with one worker, concurrency 1. Windows WSL2/Docker capacity, local model RAM, OSS licensing (`Docling` MIT vs `pypdfium2`/`pdfplumber`; `PyMuPDF` AGPLv3 restricted unless accepted) and remote hosting cost must be validated in `POC-01`–`POC-02`. TLS, backup/restore and external ingress are mandatory before any public deployment. No remote deployment is approved by this document.

## 5. LLD: package boundaries and service contracts

Routes -> application service -> domain rules -> repository/tool ports -> infrastructure adapters. Dependency injection supplies authenticated principal, repositories, clock, gateway and policy. No domain code imports HTTP handlers or another module's private tables. Transactions live in application services; workers reuse the same authorization and lifecycle rules.

| Port | Illustrative contract (not final API schema) |
|---|---|
| PaperRepository | get_owned(owner, paper_id); publish_version_locked(owner, version, fence); tombstone(owner, paper_id) |
| DocumentParser | parse_isolated(temp_bytes, limits) -> ParsedDocument |
| AssetCropper | render_region_crops(pdf_bytes, blocks, dpi) -> AssetCrop[] |
| ArticleNormalizer | normalize(parsed, norm_version) -> ArticleBlock[] |
| TermOccurrenceExtractor | extract_deterministic(blocks, glossary) -> ConceptOccurrence[] |
| Retriever | search_exact_or_filtered(scope, query, k_per_paper, index_gen) -> Evidence[] |
| ModelGateway | generate(task, schema, context, consent_policy) -> ModelResult |
| CitationVerifier | verify_chunk_ids(text, retrieved_evidence) -> VerificationResult |
| ExplanationCache | get_owned(owner, cache_key); acquire_advisory_lock(cache_key); put_validated(cache_key, result) |
| JobRepository | claim_skip_locked(worker_id); renew_lease(job, fence); transition(expected_state, fence); cancel(owner, job) |
| NoteRepository | list_owned(owner, filters); upsert(owner, note); detach_by_paper(owner, paper_version_id) |
| FeedbackRepository | create_report(owner, target_type, target_id, reason) |
| QuotaLedger | reserve_estimate(owner, provider, tokens); reconcile(corr_id, usage); summary_redacted() |
| AcademicSourceAdapter | search_rate_limited(source, query, filters); fetch_safe_pdf(url) |
| MathSandboxRunner | evaluate_ast_sandboxed(expr_ast, inputs, limits) -> MathResult |
| GraphRepository | query_neighborhood(owner, concept_id, depth); upsert_private_edge(owner, edge) |
| MemoryRepository | load_opted_in(owner); apply_confirmed_event(owner, event_id) |

Domain DTOs include IDs, owner scope internally, paper/version/index generation, provenance, schema version, status and error code. Owner identity comes from verified token, not request body. Public DTOs omit private storage paths, internal prompts and secrets. Physical schema and final endpoint schemas are deferred to Database Design and API Specification.

## 6. LLD: authentication and access

```mermaid
sequenceDiagram
 actor U as User
 participant W as Web
 participant A as API + AuthProvider
 participant D as PostgreSQL
 U->>W: Sign in (email + password)
 W->>A: POST /api/v1/auth/login (rate-limited)
 A->>D: Lookup user & verify Argon2id hash
 A->>D: Store rotated refresh_token hash
 A-->>W: Set HttpOnly SameSite=Lax JWT/refresh cookies + CSRF token
 W->>A: Request with session cookies (+ CSRF on mutations)
 A->>A: Verify JWT signature, issuer, audience, expiry & CSRF
 A->>D: Resolve owner_id and owned active resource
 alt authorized
 D-->>A: Owned active resource
 A-->>W: Response
 else invalid or inaccessible
 A-->>W: 401 or non-disclosing 404 per policy
 end
```

Self-contained FastAPI + PostgreSQL authentication behind `AuthProvider` (`DEC-002`, `ADR-002`) removes external network dependencies and free-tier pausing. Hash passwords with Argon2id; issue short-lived signed JWT access cookies (`HttpOnly; SameSite=Lax; Secure` over TLS) paired with revocable refresh tokens, CSRF double-submit/Origin enforcement, and per-IP/account login rate limiting (`FR-01-001`). Do not log tokens. Every asset, vector search, job, cache and graph query must filter by verified `owner_id` and `deleted_at IS NULL`. Negative tests use two distinct users and guessed IDs (`E2E-01`).

## 7. LLD: ingestion and publishing

```mermaid
sequenceDiagram
 actor U as User
 participant A as API
 participant T as Temp staging
 participant D as PostgreSQL
 participant S as Private storage
 participant W as Worker (SKIP LOCKED)
 participant X as Parser sandbox (--network=none)
 U->>A: Upload PDF / arXiv URL + Idempotency-Key
 A->>A: Validate auth, size (25MB), signature, SSRF & body fingerprint
 A->>T: Stream bytes to bounded temp file & compute SHA-256
 A->>D: Check duplicate SHA-256 / canonical arXiv ID (v1 vs v2)
 alt duplicate
 D-->>A: Existing paper or version prompt (409/200)
 else new or explicit version update
 A->>S: Move bytes under attempt_id storage prefix
 A->>D: Atomic TX: create paper_version + SKIP LOCKED job
 A-->>U: 202 Accepted + job ID
 end
 W->>D: Claim job via SELECT ... FOR UPDATE SKIP LOCKED + lease/fence
 W->>S: Read staged attempt_id PDF bytes
 W->>X: Parse PDF in --network=none sandbox (caps: CPU/RAM/50p)
 X-->>W: Raw layout/blocks + corrupt-CMap/scanned metrics
 W->>W: Normalize text, render 150-200 DPI crops, chunk, ONNX embed, term-span extract
 W->>D: TX: lock papers FOR UPDATE, check deleted_at IS NULL & fence, publish atomically
 U->>A: Poll GET /jobs/{id}
 A->>D: Read authoritative status
 A-->>U: Ready / partial / failed
```

Pre-storage SHA-256 duplicate checks (`ADR-009`) avoid orphan disk churn on duplicate uploads. If `Idempotency-Key` repeats with a mismatched body fingerprint, reject with `409 Conflict` (`SA-13`). A crash between temp staging and DB commit leaves an orphan temp file swept by periodic startup/cleanup; a crash during worker execution releases on lease expiry for safe attempt retry (`attempt_id` isolation). Publication transaction acquires `SELECT ... FOR UPDATE` on `papers` and verifies `deleted_at IS NULL` + active fencing token so concurrent deletion always wins (`ADR-009`).

States: `queued -> processing -> ready | partial | failed | canceled` (retry permitted from `failed` or `partial`). Garbled-encoding (`ToUnicode` printable-ratio gate) or scanned PDFs disclose unsupported V1 OCR (`FR-02-008`). Partial reader remains usable over extracted sections without RAG (`FR-02-003`). V1 limits: `25 MB`, `50 pages`, born-digital English papers; `arXiv` allowlist with manual per-hop redirect/DNS-IP checks; zero V1 `M04` LLM prewarming (`DEC-003`).

## 8. LLD: reader and contextual concept workflow

`ArticleBlock`: stable block ID per version, section/order/type, `normalized_text` (NFC Unicode, expanded ligatures, de-hyphenated line breaks computed once at ingestion), `page`, `source_bbox`, `asset_key` (mandatory 150–200 DPI PNG crop for figures/tables/fallback equations; `ADR-006`), `extraction_status`. Render typed React blocks from `normalized_text`; enforce Markdown `rehype-sanitize` (no raw HTML), KaTeX `trust: false` + `maxExpand`, and `PDF.js` with `isEvalSupported: false` + scripting disabled (`SA-19`). Offsets use Python Unicode code points mapped cleanly to JS UTF-16 indices (`POC-04`). `Enhanced` mode adds deterministic base highlights (`FR-04-001`) with zero LLM calls; `Simplified` mode generates lazy per-section AI paraphrases (`FR-03-002`); `My Notes` CRUD persists user notes in `ReaderService`/`NotesService` (`FR-03-007`).

```mermaid
sequenceDiagram
 actor U as User
 participant W as Reader
 participant A as ConceptService
 participant D as PostgreSQL (explanations + advisory_lock)
 participant G as Consent-gated ModelGateway
 U->>W: Cached hover (~200ms) OR click/Enter/dwell (>=500ms)
 W->>A: occurrence_id OR bounded cross-block selection + depth
 A->>D: Authorize owner & resolve exact normalized span
 A->>D: Lookup owner-scoped explanations cache
 alt cache hit
 D-->>A: Validated explanation
 else cache miss
 A->>D: Try pg_advisory_lock(cache_key)
 alt lock acquired
 A->>D: Retrieve paper context + verify external_ai_consent
 A->>G: Generate compact structured explanation (1 call target, 8-10s timeout)
 G-->>A: Candidate or typed failure
 A->>A: Validate Pydantic schema & citations
 A->>D: Persist valid output (if paper still active) & release lock
 else lock held by peer request
 A->>D: Bounded wait/poll on in-flight result (fail safely on timeout)
 end
 end
 A-->>W: Explanation or recoverable status
 W->>W: Ignore stale AbortController response; render accessible popup
```

Cache key: `(owner_id, paper_version_id, context_hash, depth, generation_version[, personalization_version in V3])` — `source_mode` removed per `DEC-003`. PostgreSQL serves both durable explanation storage and single-flight advisory locking (`ADR-001`), eliminating 24h Redis TTL cache drops and lock-eviction split-brain. Support both `occurrence_id` and bounded multi-block `(start_block_id, start_cp, end_block_id, end_cp)` selections (`SA-14`). Never store failed generations; allow user feedback reporting (`POST /feedback`) suppressing inaccurate highlights for the owner (`FR-04-008`). Nested prerequisite max depth `5` (`FR-04-005`), cycle guard, breadcrumb/back navigation. Never infer mastery from passive hover/click.

## 9. LLD: retrieval, chat and summaries

```mermaid
flowchart TD
 Q[Authorized question + paper scope] --> S[Validate scope, source mode & consent]
 S --> D[Dense exact/filtered retrieval top 20]
 S --> K[Sparse tsvector retrieval top 20]
 D --> F[RRF fusion]
 K --> F
 F --> R[Local ONNX cross-encoder rerank top 12-20]
 R --> C[Context budget 5-8 chunks; per-paper quotas in M10]
 C --> A{Evidence sufficient?}
 A -->|Yes| G[Stream answer with inline chunk IDs]
 A -->|No & V1 rewrite <=1 unused| RE[Bounded query rewrite or V1 library/arXiv/OpenAlex lookup]
 RE --> D
 A -->|No & exhausted| N[Abstain / qualify]
 G --> V[Deterministic zero-LLM citation ID validator]
 V -->|Valid| O[Emit final event with resolved anchors]
 V -->|Invalid tags stripped| O
```

Dense and sparse searches filter `owner_id`, authorized `paper_id`s and active `index_generation` before scoring (`ADR-003`). Use exact filtered `pgvector` scan for V1 single-paper queries (100% recall, sub-5ms), `350–500` token section-aware chunks (`50–70` overlap, tables/captions atomic) paired with 512-token `BAAI/bge-small-en-v1.5`. In V1 `paper-plus-trusted-sources`, external lookup is bounded to owner's library + `arXiv`/`OpenAlex` abstracts (`DEC-004`). For `M10` comparisons, partition retrieval independently per selected paper (`ADR-010`).

Allow at most **1** V1 query rewrite (`FR-05-006`) only when initial retrieval coverage is low. Stream tokens with inline `[C#]` passage IDs (`delta` events); run a **deterministic zero-LLM server validator** on completion resolving valid anchors into the `final` event and stripping/flagging invalid tags (`ADR-007`, removing post-stream paragraph replacement flicker and extra LLM judge calls). Abstain cleanly (`abstained` status) when evidence is insufficient. Summaries (`M06`) run lazily on demand via bounded map-reduce chunks (`<=3,500–4,000` input tokens/call).

Chat stream: persist user message and pending assistant message keyed by unique `(conversation_id, client_message_id)` (`SA-13`); SSE `status`/`delta`/`citation`/`final`/`error`/`canceled` events with monotonic sequence and correlation IDs. On disconnect/retry, resume/return authoritative status without duplicate generation. Cancel marks durable state and blocks final commit. Never present unverified output as complete.

## 10. LLD: model gateway and quota control

```mermaid
flowchart TD
 T[Typed AI task] --> P[Consent + capability + free eligibility]
 P --> B{Budget available?}
 B -->|No| F[Compatible approved fallback or local model]
 B -->|Yes| R[Reserve estimated tokens atomically]
 R --> L[Invoke provider with timeout]
 L --> C{Outcome}
 C -->|Success| V[Validate schema and reconcile usage]
 C -->|Transient| X[Bounded retry respecting Retry-After]
 C -->|Quota exhausted| F
 C -->|Permanent| E[Typed failure]
 X -->|Budget remains| L
 X -->|Exhausted| F
 F -->|Eligible and unused| R
 F -->|None| E
```

Registry records provider/model ID, free eligibility evidence, supported modalities, schema/tool/stream support, consent policy and quota settings. No runtime model ID pinned until `POC-03` verification. Atomically reserve conservative estimate (`~3.5 chars/token` + vision image-token charges) in `usage_ledger` against per-user and provider budgets; reconcile actual response usage. Respect `Retry-After` and deadlines (fail-fast `8–10s` hover, `60s` chat); target `1` LLM call per normal hover miss (`<=4–6` for V2–V3 multi-step agents), max `1–2` transient retries per provider and `1` compatible fallback. Gate all background LLM work behind `external_ai_consent`; declining disables cloud AI while preserving local reading, `My Notes` and local search (`DEC-007`). Redacted metrics stored locally in `usage_ledger` (`GET /ops/quotas`); LangSmith disabled by default.

## 11. LLD: LangGraph state and routing (V2–V3 only)

V1 (`M04`–`M06`) runs as direct deterministic async Python services with zero LangGraph supervisor or checkpoint overhead (`ADR-005`). LangGraph activates in **V2–V3** strictly for stateful multi-step workflows (`M09`, `M10`, `M14`) with deterministic UI-action dispatch. Short-term thread context derives from PostgreSQL `conversations`/`messages` (no dual checkpoint copies, guaranteeing atomic `FR-X-008` deletion). State carries `request_id`, `owner_id` (server injected), `paper_scope`, `intent`, `evidence_ids`, `budget_counters`, `canceled_flag`, `error_category`.

```mermaid
stateDiagram-v2
 [*] --> Authorize
 Authorize --> Route: valid scope
 Authorize --> Failed: denied
 Route --> Research: M09 / M10
 Route --> MathVisual: M07 / M08
 Route --> Learning: M13 study
 Route --> Implementation: M14 code
 Research --> Verify
 MathVisual --> Verify
 Learning --> Verify
 Implementation --> Verify
 Verify --> Final: grounded
 Verify --> SubgraphRefine: repair budget remains
 SubgraphRefine --> Verify
 Verify --> Qualified: insufficient or exhausted
 Final --> [*]
 Qualified --> [*]
 Failed --> [*]
```

Routing is conditional, not fan-out by default; repair loops (`SubgraphRefine -> Verify`) stay inside the active subgraph without re-entering `Route`. Interrupt/cancellation flags exit cleanly before any external or persistent write (`Canceled` / `HITL` pause). Mastery updates occur exclusively in `M12` via explicit user confirmation or validated `M13` assessments, never as an automatic side-effect of passive reading or chat. Parallel `M10` paper retrieval paces remote LLM calls via per-provider async semaphore (`<=1–2` concurrent; `ADR-010`).

## 12. LLD: V2 and V3 workflows

| Workflow | Nodes and invariants |
|---|---|
| Math (`M07`) | resolve equation crop/LaTeX (optional `M08` vision-to-LaTeX) -> parse AST -> explain variables -> evaluate AST-whitelisted SymPy/NumPy in `--network=none` sandbox (`ADR-008`) -> verify -> cite; zero `eval`/`exec` |
| Vision (`M08`) | resolve 150–200 DPI crop -> check `external_ai_consent` -> lazy on-demand consented vision call -> cache per `owner_id` -> cross-check caption/table -> cite; unavailable/unconsented -> caption-only notice |
| Discovery (`M09`) | normalize query -> rate-limited adapters (`arXiv <=1 req/3s`, `OpenAlex`/`Crossref`, `Semantic Scholar`) -> dedupe DOI/arXiv ID -> metadata + license -> user explicitly imports into `M02` |
| Comparison (`M10`) | authorize 2–5 papers -> per-paper independent retrieval (`ADR-010`) -> normalize experimental context -> paced LLM synthesis (`<=1–2` concurrent) -> flag incompatible datasets/metrics -> cite each paper |
| Concept graph (`M11`) | curated public AI/ML seed taxonomy + `owner_id`-isolated private concepts/edges -> validate provenance -> cycle-safe bounded neighborhood traversal -> render React Flow |
| Learning memory (`M12`) | single mastery core (`unknown`/`learning`/`understood` + confidence + `30d` staleness -> `beginner`/`intermediate`/`advanced`); updated solely by explicit confirmation or validated `M13` grade; block ingestion/tool writes |
| Study (`M13`) | reuse V1 `My Notes` -> grounded flashcards/quiz/rubric -> deterministic MCQ/cloze grading + SM-2 review scheduler -> sanitized Markdown export with readable citations |
| Implementation (`M14`) | retrieve method & links -> pseudocode + PyTorch snippets validated statically via non-executing `ast.parse()` -> discover official repos via paper links / GitHub Search API (bounded README size, injection guard) |

Voice V4 (`M15`) remains deferred: audio capture, ASR, text turn, cited response, TTS, barge-in/cancellation over existing decoupled services, subject to separate feasibility and mic consent approval.

## 13. Data lifecycle, consistency, deletion and DB prep

```mermaid
sequenceDiagram
 actor U as User
 participant A as API
 participant D as PostgreSQL
 participant W as Cleanup worker (SKIP LOCKED)
 participant S as Storage / assets
 U->>A: Delete paper (delete_notes=false, delete_memory=false) or account
 A->>D: TX: tombstone paper, revoke access, cancel active jobs, enqueue cleanup job
 A-->>U: Access revoked immediately; cleanup pending
 W->>D: Drain active ingestion leases for paper_id
 W->>S: Remove scoped PDFs and region crops
 W->>D: Delete chunks, occurrences, chats, private explanations; detach notes/mastery (`paper_version_id=NULL`) unless cascade opted in
 W->>D: Record cleanup completion
```

Tombstone immediately hides all access paths, including cache hits and late workers (`ADR-009`). Cleanup worker drains active ingestion leases before removing staged `attempt_id` files and DB rows. Following `DEC-006`, paper deletion removes indexes, chunks, chats, annotations and private `explanations` caches while keeping user `notes` (`paper_version_id = NULL` with `paper_title_snapshot`/`citation_snapshot`) and `M12` mastery detached by default unless cascade deletion is opted in; account deletion (`DELETE /me`) removes all user records. Proposed physical cleanup target `24h` under healthy worker; local Docker volumes keep `0d` backup retention unless backups are enabled (`30d` cap with tombstone reapplication).

**Database Design Readiness Rules (for `DATABASE_DESIGN.md`):**
- Carry `owner_id` on every tenant-owned table and enforce **composite foreign keys** `(paper_version_id, owner_id)` so cross-owner rows cannot join at the SQL level (`SA-17`).
- Enforce single active version via partial unique index `paper_versions(paper_id) WHERE is_active = true` (or `papers.active_version_id` FK), active duplicate detection via `(owner_id, content_sha256) WHERE deleted_at IS NULL`, idempotent messaging via `(conversation_id, client_message_id)`, and `explanations` uniqueness on `(owner_id, paper_version_id, context_hash, depth, generation_version)`.
- Version `chunks` with `embedding_model` and `index_generation` for side-by-side re-indexing. No migrations created in this phase.

## 14. Cross-cutting failure and security controls

| Failure/threat | Control | Verification |
|---|---|---|
| Cross-user ID guessing | verified principal, composite `(id, owner_id)` FKs, scoped vector/cache/graph queries | two-user negative tests (`E2E-01`) |
| Malicious PDF / decompression | `25 MB / 50p` stream caps, `--network=none` parser sandbox (`ADR-008`), `ToUnicode` CMap check, `PDF.js` JS off | malformed/corrupt/bomb fixtures (`E2E-15`) |
| SSRF via import | HTTPS allowlist, `follow_redirects=False` + per-hop DNS/IP private-range denial | local/private IP & redirect tests (`E2E-06`) |
| Prompt injection (PDF/repo) | delimited untrusted evidence, `M12` write-blocks, bounded repo README fetch, verified `[C#]` & URLs | adversarial PDF & README fixtures (`E2E-06`, `E2E-15`) |
| XSS / Math sandbox RCE | typed React blocks, `rehype-sanitize`, KaTeX `trust: false`, `M07` AST whitelist in `--network=none` (`ADR-008`) | XSS & `__import__` AST payloads (`E2E-14`) |
| Worker crash / publish-delete | `SKIP LOCKED` + lease/fence, `attempt_id` staging, `papers FOR UPDATE` lock + lease drain (`ADR-009`) | kill/restart & delete-during-ingest races |
| Single-flight lock contention | PostgreSQL `pg_advisory_lock` + transactional status + bounded waiter timeout (`ADR-001`) | concurrent miss coalescing tests (`E2E-14`) |
| Model timeout / 429 / consent | atomic `usage_ledger`, fail-fast deadlines (`8-10s`/`60s`), no paid failover, `external_ai_consent` gate | stub 429 & consent-declined tests (`E2E-05`, `E2E-13`) |
| Duplicate requests | owner-scoped `Idempotency-Key` + SHA-256 fingerprint (`409` mismatch) + unique `client_message_id` | replay, mismatch (`409`), SSE reconnect tests |
| Invalid citations | deterministic server `[C#]` check against retrieved context, strip/flag unverified, abstain (`ADR-007`) | fabricated citation tests (`E2E-04`) |

## 15. Observability, evaluation and release gates

Correlate request/job/attempt IDs across web, API and worker in local `usage_ledger` / structured JSON logs; record durations, status, queue age, cache hit, retrieval ranks, model usage (`token consumption`, `task completion time`) and errors—never raw private paper text. LangSmith disabled by default (`FR-X-006`). Two-tier evaluation strategy:
1. **Automated Offline CI Gate:** deterministic parser reading order, provenance coverage, `[C#]` validity, `Recall@5`, abstention accuracy, `p95 <= 300 ms` warm-cache hover, `token consumption` caps, zero-paid-API assertion using local synthetic PDFs plus SHA-256-verified fetch manifests into gitignored `.eval_cache/` (`ADR-011` — no third-party PDFs committed to git).
2. **Milestone Benchmark Audit:** frozen open-licensed arXiv corpus scored for term precision `>=85%`, `Recall@5 >=85%`, citation correctness `>=95%`, faithfulness `>=90%`, agent task success `>=90%` (V2/V3) and usability checks, recording hardware, sample size and model versions.

| Gate | Evidence required |
|---|---|
| Foundation | 4-container Docker boot, migrations, self-contained JWT/CSRF/rate-limit auth, tenant tests (`E2E-01`) |
| V1 | `FR-01`–`06` + `FR-X`; `POC-01`–`04`, reader accessibility, split hover/cache, RAG eval, `E2E-01`–`06`, `E2E-11`, `E2E-13`–`15` |
| V2 | `FR-07`–`10`; AST math sandbox, crop vision fallback, external source controls, `M10` quotas, `E2E-07`–`08` |
| V3 | `FR-11`–`14`; graph/memory consent & deletion, SM-2 study & `ast.parse` implementation, `E2E-09`–`11` |
| V4 | `FR-15`, separate owner approval and voice feasibility (`E2E-12`) |

## 16. Decisions, POC gates and remaining validations

- All architectural contradictions between `v1.0` HLD/LLD and `v1.1` baselines are reconciled via `DEC-001`–`DEC-009` and `ADR-001`–`ADR-011` in `docs/DECISION_LOG.md`.
- Required Phase 01 POCs before locking physical migrations (`DATABASE_DESIGN.md`):
  1. `POC-01`: `Docling` (MIT) vs permissive `pypdfium2`/`pdfplumber` (and `PyMuPDF` AGPLv3 license check) RAM/speed/reading-order/`ToUnicode`/crop benchmark in `--network=none` WSL2 Docker.
  2. `POC-02`: `BAAI/bge-small-en-v1.5` (512-tok ONNX) + MiniLM cross-encoder CPU latency, RAM and `Recall@5` on `350–500` token chunks.
  3. `POC-03`: Owner live Gemini AI Studio & Groq free-tier account limits, model IDs, vision availability, fail-fast timeouts (`8–10s`) and privacy terms.
  4. `POC-04`: Deterministic term-span extraction + NFC/ligature normalization + Python code-point to JS UTF-16 offset alignment.
- Remaining operational confirmations for Database/API specs: exact backup SLA (`0d` local default vs 30d if enabled), exact package versions, and target concurrency after `POC-01`–`02`.

## 17. Antigravity handoff

Canonical path: `docs/SYSTEM_ARCHITECTURE.md` alongside `docs/PRD.md`, `docs/FRD.md`, `docs/TECHNICAL_DESIGN.md` and `docs/DECISION_LOG.md`. Reconciled as **v1.1**; ready for Phase 01 POCs (`POC-01`–`04`) and **Database Design (`docs/DATABASE_DESIGN.md`)** + OpenAPI v1 specification. Do not begin application implementation until Database Design, API spec and POC gates pass. Check installed Antigravity model selector and free quota per task; official docs: https://antigravity.google/docs/models/ and https://antigravity.google/docs/plan/.
