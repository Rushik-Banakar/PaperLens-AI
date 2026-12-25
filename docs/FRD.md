# PaperLens AI — Functional Requirements Document

**Version:** 1.1 | **Date:** 15 December 2026 | **Status:** Approved baseline (v1.1) — Ready for Technical Design  
**Parent:** `docs/PRD.md` v1.1 | **Scope:** M01–M14; M15 deferred

## 1. Purpose and conventions

This document specifies observable product behavior, not implementation architecture. Each requirement below has a stable ID, priority and acceptance test. The behavior column specifies the user action, input and expected output; module preconditions and shared rules apply to every row. P0 = mandatory for the module's release; P1 = desirable, may be deferred only with recorded approval; D = future voice release. All PRD features remain in scope. Acceptance tests are specifications, not executed results.

## 2. Actors and user journey

- Visitor: register or sign in; cannot access private resources.
- Authenticated learner/engineer: manages own papers, reading, conversations, notes, study profile and exports.
- Processing service: validates and processes documents, indexes evidence, generates AI outputs within explicit authorization and quotas.
- Developer/operator: inspects redacted operational metrics and configuration; no implicit permission to view private content.

Journey: sign in → set proficiency → upload/import → monitor processing → read enhanced article → hover/select concept → explore prerequisites → ask grounded questions → inspect evidence → save notes → resume later → discover/compare papers → assess knowledge → implementation guidance. Voice is a later optional entry point.

## 3. Shared functional rules

| ID | Priority | Rule and acceptance test |
|---|---|---|
| FR-X-001 | P0 | Authorize every private read/write/export and background job by owner. Test two accounts and guessed identifiers; deny unauthorized access without leaking resource existence. |
| FR-X-002 | P0 | Preserve document ID, source version, page/section and span or asset identifier for evidence. Clicking a valid citation opens corresponding source; invalid references are rejected. |
| FR-X-003 | P0 | Distinguish original text, paraphrase, external evidence and generated examples. On insufficient evidence, explicitly abstain or qualify; no fabricated citations. |
| FR-X-004 | P0 | Only configured free-eligible providers may be invoked. Bound retries and tool calls; on quota exhaustion return cached content or clear unavailable state. Never enable billing or paid fallback. |
| FR-X-005 | P0 | Treat PDFs, retrieved text and external repo content as untrusted data. Ignore embedded instructions; sanitize Markdown/HTML and enforce KaTeX `trust: false`; disable PDF.js scripting; sandbox parsers and math tools; enforce DNS-rebinding IP checks across all HTTP redirects and bound archive sizes. |
| FR-X-006 | P0 | Disclose external processing and obtain explicit user consent before transmitting user content externally; gate background LLM tasks behind consent. Declining leaves local reading, notes and local semantic/keyword search functional (cloud AI disabled unless local Ollama is enabled). Do not log secrets or raw private content by default. |
| FR-X-007 | P0 | Provide accessible keyboard/touch equivalents, visible focus, readable contrast, loading, empty and error states. Keyboard users can complete core reading and study actions. |
| FR-X-008 | P0 | Paper deletion revokes access immediately and removes stored PDFs, indexes, chunks, chats, annotations and private caches via a tracked cleanup job; study notes and M12 mastery remain detached by default unless removal is requested. Account deletion removes all personal records. Failed cleanup remains visible for retry; backup retention policy disclosed. |
| FR-X-009 | P0 | Mutating operations are idempotent where retried; duplicate events do not create duplicate records. Concurrent requests cannot expose another user's data. |
| FR-X-010 | P0 | AI outputs record correlation ID, provider/model, evidence IDs, generation version and status; record latency/token usage without sensitive payloads. Interrupted streams are marked incomplete and can be retried. |
| FR-X-011 | P0 | Enforce per-user rate limits on auth, upload and AI generation endpoints; expose redacted quota, token usage and active model configuration to the developer/operator role. |

## 4. Module requirements

### M01 — Authentication and research workspace (V1)
Preconditions: visitor for signup/signin; authenticated owner for private operations. Dependencies: shared authorization and persistence.

| ID | Priority | Functional behavior / business rules | Acceptance criteria |
|---|---|---|---|
| FR-01-001 | P0 | Register, sign in, sign out and recover account using self-contained FastAPI + PostgreSQL JWT/HTTP-only cookie auth (abstracted behind an auth adapter) with login rate limiting. | Valid user enters workspace; invalid credentials show safe error; signed-out session cannot access private API; repeated failed logins are throttled. |
| FR-01-002 | P0 | Display personal dashboard and library with title, status, reading progress (tracked by visited section/scroll ratio) and last opened time; search/filter own papers; hide unimplemented V2/V3 nav routes. | Empty library shows upload action; account A never sees B's papers; future-release links are not shown active in V1. |
| FR-01-003 | P0 | Set beginner/intermediate/advanced proficiency and update it at any time. | Setting persists across sessions and is used as default for subsequent explanations. |
| FR-01-004 | P0 | Record last reading position, reading history and bookmarks per paper/version. | Reopening returns to saved section; missing anchor falls back to nearest valid section with notice. |
| FR-01-005 | P0 | Delete a paper or account after explicit confirmation; explain that paper deletion removes indexes/chats/private caches while keeping study notes and M12 memory detached unless cascade removal is opted in. | Confirmed deletion follows FR-X-008; optional cascade removes linked notes/memory when selected; cancel changes nothing. |

### M02 — Ingestion and document intelligence (V1)
Preconditions: authenticated user; valid upload/import. Dependencies: M01. Outputs: versioned article, assets, evidence index, processing status.

| ID | Priority | Functional behavior / business rules | Acceptance criteria |
|---|---|---|---|
| FR-02-001 | P0 | Upload PDF or import supported public arXiv URL. Validate PDF signature, parser memory/time bounds, configured V1 limits (25 MB / 50 pages) and source; block private networks and unsafe redirects. | Valid born-digital PDF accepted; corrupt, encrypted, oversized, bomb-malformed and unsupported files rejected or clearly marked unsupported. |
| FR-02-002 | P0 | Detect duplicate content within owner library using content hash and canonical arXiv ID; offer existing paper or explicit new-version update (e.g., arXiv v2). | Re-upload does not duplicate storage/index; version update links explicitly; other owners' documents remain private. |
| FR-02-003 | P0 | Create processing job and show queued, processing, ready, partial or failed status with stage and actionable error; allow reading/RAG on successfully extracted sections when status is partial. | Failed job can retry safely; ready only after required text and index are usable; partial mode flags missing pages/assets cleanly. |
| FR-02-004 | P0 | Extract title, authors, abstract, ordered sections, paragraphs and references with source page anchors. | Representative two-column papers preserve reading order; unknown metadata is marked missing. |
| FR-02-005 | P0 | Extract supported figures, tables, captions and equations, preserving bounding-box page-region image crops as first-class fallbacks (including vector diagrams). | Unextractable asset falls back to region image or is marked unavailable; never substitute invented equation or table values. |
| FR-02-006 | P0 | Create section-aware chunks and local embeddings with provenance; index only current active document version. | Retrieved chunk maps to actual page; repeated processing does not duplicate active chunks. |
| FR-02-007 | P0 | Permit retry (from failed/partial) and cancellation of pending/processing jobs; prevent deleted/canceled jobs from republishing data. | Cancellation stops or discards late outputs; retries resume safely or rebuild atomically. |
| FR-02-008 | P0 | Detect likely scanned/no-text or garbled-encoding (corrupt-font) PDFs via printable-text quality thresholds and disclose unsupported V1 OCR behavior. | No blank or gibberish document presented as ready; original PDF remains available if safely stored. |

### M03 — Enhanced research reader (V1)
Preconditions: ready or readable partial paper; M01–M02. M04 supplies highlights; reading itself is independent of model availability.

| ID | Priority | Functional behavior / business rules | Acceptance criteria |
|---|---|---|---|
| FR-03-001 | P0 | Display structured article as default with headings, paragraphs and navigation. | TOC jumps to exact section; incomplete sections visibly flagged. |
| FR-03-002 | P0 | Offer Original (faithfully extracted text), Enhanced (verbatim extracted structure plus interactive highlights and rendered assets, requiring zero LLM calls), Simplified (lazy per-section labeled AI paraphrase) and original PDF reference. | Switching modes preserves section context; Enhanced works offline/quota-zero; original claims remain unchanged. |
| FR-03-003 | P0 | Render supported assets and equations; link each to original page. | Missing assets offer source crop fallback, not broken or invented content. |
| FR-03-004 | P0 | Display validated technical spans from M04 (anchored to Original offsets), enable selecting text and requesting explanation/chat. | Selected passage and section are correctly passed; ordinary reader still works if highlights unavailable or in Simplified view. |
| FR-03-005 | P0 | Save highlights, annotations (anchored to Original block offsets), bookmarks and reading position per version. | Reload restores saved items; edited/deleted annotations reflect immediately. |
| FR-03-006 | P0 | Provide 3-pane desktop reader (left navigation/TOC, central article/PDF reference, right assistant/evidence panel) with responsive narrow-screen collapse, keyboard navigation and citation jump to source. | Desktop and touch layouts usable; quota failure or declined external consent does not block reading or saved notes. |
| FR-03-007 | P0 | Provide V1 My Notes view/drawer to list, search, edit and delete saved M04 explanation notes and reader notes across owned papers. | Saved notes appear in My Notes, survive reload, and remain editable/deletable independent of AI quota. |

### M04 — Contextual concept explainer (V1; signature feature)
Preconditions: readable article and valid term or selected text. Dependencies: M02–M03, shared evidence/provider services; M12 later supplies personalization.

| ID | Priority | Functional behavior / business rules | Acceptance criteria |
|---|---|---|---|
| FR-04-001 | P0 | Identify domain terms using deterministic lexicon/phrase matching plus optional bounded context disambiguation (when consented/available), applying longest-match precedence for overlaps and binding strictly to exact Original spans. | Every highlight maps to exact article text; invalid spans discarded; deterministic base highlights work even if LLM quota is exhausted. |
| FR-04-002 | P0 | Open cached floating explanation on hover (~200 ms), click, touch or keyboard activation; trigger uncached LLM generation only on click, Enter or explicit sustained dwell (>=500 ms) with client debounce; dismiss with Escape or outside action. | Moving into popup allows interaction; dismissal restores focus; rapid pointer sweeps do not trigger uncached request storms. |
| FR-04-003 | P0 | Return definition, role in paper, example/analogy, prerequisite list and evidence references; distinguish external knowledge. | Example is labeled illustrative; paper-specific claims cite source; unavailable evidence is disclosed. |
| FR-04-004 | P0 | Support beginner/intermediate/advanced depth; default to user profile, permit per-request override. | Changing depth changes explanation without altering original text; chosen preference remains visible. |
| FR-04-005 | P0 | Explore prerequisite concepts within popover or detail panel with breadcrumb/back navigation up to a bounded depth (max 5); handle concepts absent from current paper cleanly and prevent cycles. | User explores a prerequisite and returns to original concept without losing reading position; out-of-paper prerequisites omit fabricated paper roles. |
| FR-04-006 | P0 | Generate explanations strictly on demand; cache per `(owner_id, paper_version_id, span_or_concept, depth, generation_version)` with strict tenant isolation. *(Optional P1 bounded warm-up only with explicit consent and surplus quota.)* | Repeated eligible requests return cache with zero generation calls; changed version invalidates stale entry; private caches never leak across users. |
| FR-04-007 | P0 | Deduplicate concurrent misses (singleflight); provide loading, retry and unavailable states. | Multiple requests for same key produce at most one active generation; failed generation is not saved as valid explanation. |
| FR-04-008 | P0 | Save explanation as study note with source, depth and generation metadata; report inaccurate highlight or explanation (suppressing bad highlight for owner without altering source text). | Saved note survives reload and appears in My Notes; feedback is recorded without silently modifying original text. |

### M05 — Research RAG assistant (V1)
Preconditions: owner has indexed paper; M01–M02; M03 for selection context. V1 external retrieval uses owned library papers plus bounded arXiv/OpenAlex abstract lookup; M09 adds full discovery UI.

| ID | Priority | Functional behavior / business rules | Acceptance criteria |
|---|---|---|---|
| FR-05-001 | P0 | Ask question scoped to active paper, section or selection (bounded selection size). Maintain session context and allow new conversation. | Pronoun follow-up uses correct session; new conversation does not inherit unrelated chat context. |
| FR-05-002 | P0 | Retrieve semantic and keyword evidence, filter by owner/paper version and rerank locally where feasible. | Relevant passage returned for annotated questions; no cross-user chunks; retrieval failure explicit. |
| FR-05-003 | P0 | Provide paper-only and paper-plus-trusted-sources modes. In V1 trusted-sources mode, retrieve only from owner's library papers and bounded arXiv/OpenAlex abstract endpoints and label external evidence separately. | Paper-only makes no external retrieval; external mode links actual retrieved identifiers/URLs, never invented URLs. |
| FR-05-004 | P0 | Generate and stream answer with inline chunk citations, run server-side post-stream citation ID verification, and abstain for unsupported questions. | Click citations jump to source; unverified citation IDs are stripped/flagged; disconnect/stop marks response incomplete; retry does not duplicate completed turn. |
| FR-05-005 | P0 | Persist and reopen chat history; delete conversation on request. | Conversation remains scoped to owner and paper; deleted thread unavailable. |
| FR-05-006 | P0 | Bound V1 retrieval refinement to at most 1 rewrite plus bounded history/context budget, provider fallback and quota handling; avoid claiming verification beyond evidence. | Exhausted providers show clear state and preserve input; no paid call or unbounded loop. |

### M06 — Paper summary and breakdown (V1)
Preconditions: readable/indexed paper; M02 and M05 evidence services. Generated lazily on demand and cached to preserve free-tier quotas.

| ID | Priority | Functional behavior / business rules | Acceptance criteria |
|---|---|---|---|
| FR-06-001 | P0 | Generate structured overview lazily on user request using bounded map-reduce chunking: motivation, gap, method, architecture, datasets, results, contributions, limitations, future work. | Missing fields marked not reported; author claims and AI observations separated; long papers do not overflow TPM limits. |
| FR-06-002 | P0 | Generate per-section summaries lazily on demand with source anchors. | Each summary references correct section; partial source coverage is disclosed. |
| FR-06-003 | P0 | Preserve quantitative values, units, dataset, split and experimental context where reported. | Sampled benchmark values match source; absent conditions marked unknown. |
| FR-06-004 | P0 | Cache versioned summaries, allow explicit regeneration and show status. | Cached summary remains available during quota exhaustion; stale version is identified. |

### M07 — Mathematical equation intelligence (V2)
Preconditions: selected source equation or user-selected mathematical text; M02–M05, plus optional M08 vision-to-LaTeX assistance when equation extraction fell back to crop images.

| ID | Priority | Functional behavior / business rules | Acceptance criteria |
|---|---|---|---|
| FR-07-001 | P0 | Render equation with source image fallback (and optional M08 vision-to-LaTeX) and explain notation, variables, operations and intuition. | Explanation references actual formula; unreadable notation flagged. |
| FR-07-002 | P0 | Provide derivation where justified and prerequisite links, marking assumptions and skipped steps. | Unsupported derivation is labeled; no false claim of author-provided proof. |
| FR-07-003 | P0 | Generate numerical example and use AST-whitelisted symbolic/numeric tools (SymPy/bounded NumPy in isolated no-network/no-FS sandbox with strict CPU/memory/time limits; zero arbitrary `eval`/`exec`). | Example is reproducible and labeled generated; disallowed ops, timeouts or tool errors reported safely without execution. |

### M08 — Multimodal research intelligence (V2)
Preconditions: selected figure/table asset (bounding-box page-region crop plus extracted text/caption); M02–M05. Vision calls execute lazily on demand and are cached.

| ID | Priority | Functional behavior / business rules | Acceptance criteria |
|---|---|---|---|
| FR-08-001 | P0 | Explain diagram/architecture lazily using bounding-box page-region crop (covering vector and raster figures), caption and surrounding evidence; break down components and relationships. | Correct asset citation; unreadable labels not guessed; repeated view uses cache. |
| FR-08-002 | P0 | Interpret graph/table metrics (including multi-page split tables where extracted), axes, units, trends and experimental context. | Values match legible source; uncertain values explicitly qualified. |
| FR-08-003 | P0 | Answer follow-ups grounded in selected visual and related text; fall back to caption-only if vision unavailable or unconsented. | Caption-only response labeled; no claim to have inspected unavailable image. |

### M09 — Research discovery (V2)
Preconditions: authenticated user; approved academic endpoints; M01–M02 for import, M05 for shared external evidence adapter.

| ID | Priority | Functional behavior / business rules | Acceptance criteria |
|---|---|---|---|
| FR-09-001 | P0 | Search by natural language and filter by year/domain/relevance via rate-limited per-provider queues (e.g., arXiv <=1 req/3s single connection; OpenAlex/Crossref/Semantic Scholar polite pools); display metadata. | Results derive from actual API records; pagination, throttling and empty/error states work. |
| FR-09-002 | P0 | Recommend related/prerequisite papers and explore references with reasons. | Recommendation distinguishes verified citation relationship from semantic similarity; missing metadata flagged. |
| FR-09-003 | P0 | Deduplicate results by stable identifier and import lawfully accessible PDF (supporting explicit version updates in M02). | Paywalled/unavailable source links out without bypass; imported paper follows M02 validation. |
| FR-09-004 | P0 | Use bounded research tool calls (max 3) and cache within policy; optionally personalize when M12 exists. | Rate limit preserves previous results and shows retry state; personalization off works independently. |

### M10 — Multi-paper comparison (V2)
Preconditions: at least two accessible indexed papers (2–5 per request); M02, M05–M06, M09 optional.

| ID | Priority | Functional behavior / business rules | Acceptance criteria |
|---|---|---|---|
| FR-10-001 | P0 | Select explicit paper set for cross-paper Q&A; synthesize from M06 structured breakdowns plus targeted retrieval within token budget. | Response cites correct paper and does not search unselected private papers. |
| FR-10-002 | P0 | Compare methods, architectures, datasets, metrics, limitations and contributions in structured report. | Missing fields marked not reported; incompatible benchmark conditions flagged, no misleading ranking. |
| FR-10-003 | P1 | Identify conflicting findings and research timeline with source dates and evidence. | Chronology uses verified dates; conflicts describe context rather than invent consensus. |
| FR-10-004 | P0 | Save/reopen comparison reports and update explicitly when paper set changes. | Report records paper versions; deletion invalidates unavailable evidence links visibly. |

### M11 — Adaptive concept graph (V3)
Preconditions: extracted concepts; M04; M12 unified mastery core.

| ID | Priority | Functional behavior / business rules | Acceptance criteria |
|---|---|---|---|
| FR-11-001 | P0 | Create canonical concept nodes, aliases and typed prerequisite/related edges with evidence and confidence; enforce strict `owner_id` isolation on private paper nodes/edges over a curated public AI/ML seed taxonomy. | Ambiguous aliases remain separate; unsupported edges labeled inferred; private paper concepts never leak across users. |
| FR-11-002 | P0 | Visualize interactive bounded-neighborhood graph across owned papers; click node to inspect explanation, sources and status. | Graph loads bounded neighborhood cleanly; cycles handled without infinite traversal. |
| FR-11-003 | P0 | Display and manually adjust `unknown`, `learning` and `understood` states synced through M12's single mastery source of truth. | Clicking a concept alone does not mark mastery; explicit confirmation persists and syncs with M12. |
| FR-11-004 | P1 | Recommend ordered learning path from prerequisites and knowledge gaps. | Known concepts can be skipped; cycles/uncertain dependencies disclosed. |

### M12 — Personalized learning memory (V3)
Preconditions: authenticated user; M01, M04–M05; single source of truth for user mastery updated solely by explicit user actions and validated M13 assessments (never raw PDF/repo ingestion).

| ID | Priority | Functional behavior / business rules | Acceptance criteria |
|---|---|---|---|
| FR-12-001 | P0 | Store short-term conversation state and opt-in long-term learning profile with source, timestamp and confidence. | Separate sessions and users; disabling memory prevents new long-term writes. |
| FR-12-002 | P0 | Adapt explanation depth and revision recommendations using unified mapping (`unknown`/`learning`/`understood`, confidence, staleness cutoff e.g. 30 days -> `beginner`/`intermediate`/`advanced`); honor explicit override. | Beginner override beats inferred mastery; stale/uncertain mastery not treated as fact. |
| FR-12-003 | P0 | Update memory only from explicit confirmation or validated assessment events, with user review/edit/delete controls; block background document/tool injection writes. | User correction overrides inference; deleted memory not retrieved or regenerated from deleted/untrusted sources. |
| FR-12-004 | P0 | Provide memory visibility, opt-out and reset (clearing user-scoped personalization caches). | Reset removes relevant profile records and user personalization cache; ordinary paper reading remains available. |

### M13 — Study companion and assessment (V3)
Preconditions: selected paper/concepts; M03/M04 V1 notes, M05–M06; M12 unified mastery core.

| ID | Priority | Functional behavior / business rules | Acceptance criteria |
|---|---|---|---|
| FR-13-001 | P0 | Generate editable structured notes (building on V1 My Notes) and flashcards from selected evidence; export portable Markdown with readable citations. | Export preserves headings, code, math text and readable citation references; edited notes persist. |
| FR-13-002 | P0 | Generate quizzes, interview questions and concept assessments with difficulty and grounded answer keys (deterministic grading for MCQ/cloze). | Answer hidden until submission/reveal; unsupported questions flagged or excluded. |
| FR-13-003 | P0 | Evaluate open-ended answers with rubric, feedback and uncertainty; permit correction of AI grading. | Results record attempts and evidence; unverified grade does not automatically establish mastery. |
| FR-13-004 | P1 | Schedule deterministic spaced repetition (SM-2) and display Learning Progress dashboard and due cards. | Completed review updates next due date; timezone-aware scheduling and manual reset work. |

### M14 — Research-to-implementation (V3)
Preconditions: selected paper/algorithm; M05–M07, M09 optional.

| ID | Priority | Functional behavior / business rules | Acceptance criteria |
|---|---|---|---|
| FR-14-001 | P0 | Produce algorithm breakdown, implementation steps, pseudocode and Python/PyTorch examples with assumptions; validate syntax statically via non-executing `ast.parse`. | Generated code explicitly labeled illustrative; paper-specific choices cite evidence; syntax errors caught without code execution. |
| FR-14-002 | P0 | Explain tensor shapes and data flow; map snippets to concepts. | Example dimensions internally consistent or uncertainty flagged. |
| FR-14-003 | P0 | Discover official repositories via verified author/paper links or GitHub Search API; bound fetched README/file size and reject prompt injection. | No invented repository URLs; unavailable official code stated; oversized/binary repo files skipped safely. |
| FR-14-004 | P1 | Suggest experiments, datasets, metrics and validation plan; identify compute limitations and reproducibility gaps. | Proposed experiments distinguish paper results from expected outcomes; no unrestricted execution or package installation. |

### M15 — Voice assistant (V4, deferred)
Preconditions: explicit microphone consent, supported local/free speech service, active paper; M05, M12 optional.

| ID | Priority | Functional behavior / business rules | Acceptance criteria |
|---|---|---|---|
| FR-15-001 | D | Capture speech with visible recording controls, transcript and stop; allow text fallback. | Permission denial handled; recording stops on user action; no covert capture. |
| FR-15-002 | D | Use same grounded assistant with active paper/section and conversational follow-ups; provide streamed spoken response and visible citations. | Spoken answer aligns with text; citations remain inspectable. |
| FR-15-003 | D | Support interruption, cancel speech and recover from recognition/network/quota failures. | New utterance can interrupt playback; no stale audio after stop. |
| FR-15-004 | D | Apply opt-in audio retention and personalization controls; no audio retained by default. | User can delete retained transcript/audio; no paid service invoked. |

## 5. Functional data and state contracts

These are logical records, not a final database schema.

| Record | Minimum information |
|---|---|
| User/profile | owner ID, proficiency, preferences, consent and memory settings |
| Paper/version | owner, content identity, source URL, metadata, storage reference, status |
| Section/span/asset | paper version, ordered section, page, exact text or asset reference |
| Chunk | paper version, section/page/span, text, index version |
| Concept/explanation | owner ID, paper version, canonical term, contextual span, depth, evidence, generation version, status |
| Conversation/message | owner, paper scope, message role/text, status, evidence, timestamps |
| Note/bookmark | owner, optional paper version (nullable when detached), note type, anchor, source metadata, saved content, timestamp |
| Learning graph/profile | owner ID, concept IDs, typed edges, evidence, unified mastery state, confidence, staleness timestamp, opt-in |
| Assessment/review | question, answer key/rubric, attempt, feedback, SM-2 next due date |
| Processing job | owner, target version, stage, status, error category, attempt count |
| FeedbackReport | owner, target type (highlight/explanation/grade), target ID, reason, timestamp |
| TelemetryQuota | correlation ID, provider/model, tokens, latency, status, owner/system bucket (redacted) |

Processing transitions: queued → processing → ready / partial / failed / canceled (retry permitted from failed or partial). Deletion is separate: active → deleting → deleted, with cleanup-failed retry path and detached-note preservation by default. Chat transitions: submitted → retrieving → generating → complete / abstained / incomplete / failed / canceled. Never present partial or unverified-citation output as complete.

## 6. Approved baseline defaults and remaining TDD validations

Defaults below reflect v1.1 Product Owner decisions; hardware-dependent parameters remain subject to Phase 01 TDD benchmarking.

| Item | Approved v1.1 baseline |
|---|---|
| Upload | 25 MB, 50 pages per PDF in V1; born-digital English AI/ML papers; scanned/garbled/encrypted unsupported in V1 |
| Import | Public arXiv URLs only in V1; validate redirects, resolved IPs and downloaded content signature |
| External evidence | V1 trusted-sources mode: owner's library papers plus bounded arXiv and OpenAlex abstract lookup (reused by M09) |
| Hover | ~200 ms intent delay for cached popups; click, Enter or >=500 ms sustained dwell with debounce for uncached generation |
| Comparison | 2–5 papers per request initially; configurable |
| Tool/retry budgets | V1 RAG: max 1 query refinement; V2–V3 agent workflows: max 3 tool/refinement calls; max 2 transient retries per provider respecting retry-after |
| Retention | User-controlled deletion: immediate access revocation; remove chunks/chats/private caches; keep study notes and M12 mastery detached unless cascade opted in; physical backup SLA finalized in TDD |
| Authentication | Self-contained FastAPI + PostgreSQL JWT/HTTP-only cookie auth for local Docker Compose baseline (behind an auth interface) |
| Tenant isolation | Strictly `user_id`-isolated across M04 caches, M05 chats and M11 private concept graphs in V1–V3 |
| Browser support | Current Chrome/Edge desktop initially; responsive touch and Firefox/Safari validation before broader release |
| Concurrency | Single-user/local Docker Compose baseline; load-test target set after benchmark |
| Voice | V4 only; hardware, latency, consent and provider feasibility unresolved |

## 7. End-to-end acceptance scenarios

| Test | Requirements | Expected result |
|---|---|---|
| E2E-01 | M01, FR-X-001 | Two accounts cannot access each other's papers, notes, chat, exports or jobs even using guessed IDs. |
| E2E-02 | M02–M03 | Upload public two-column paper; process, navigate sections, inspect original PDF and restore reading position. |
| E2E-03 | M04 | Hover attention term, switch depth, explore prerequisite, return, save note; repeat request incurs no generation call when cache valid. |
| E2E-04 | M05–M06 | Ask grounded question and unanswerable question; inspect citations and structured results; external sources labeled distinctly. |
| E2E-05 | FR-X-004, M03–M05 | Simulate provider 429 and all providers unavailable; cached reader remains usable, no paid or infinite retries. |
| E2E-06 | FR-X-005, M02 | Upload paper with embedded malicious instructions and attempt unsafe import; no tool execution or private network access. |
| E2E-07 | M07–M08 | Explain source equation and figure; verify numeric example; handle unreadable asset honestly. |
| E2E-08 | M09–M10 | Discover/import two papers and compare non-equivalent benchmark results with accurate source links. |
| E2E-09 | M11–M13 | Explore graph, complete quiz, correct mastery, revisit later, export notes and reset memory. |
| E2E-10 | M14 | Generate implementation guidance with source mapping and no unsupported official repo claim or code execution. |
| E2E-11 | FR-X-008, M01–M14 | Delete paper (with detached notes preserved vs optional cascade checked) and delete account; confirm no retrieval from removed index, private caches or orphaned jobs. |
| E2E-12 | M15 | Future: microphone permission, spoken Q&A, interruption, consent and text fallback. |
| E2E-13 | FR-X-006, M03–M05 | Decline external AI consent: local reading, V1 My Notes and local search remain active with zero outbound cloud LLM calls. |
| E2E-14 | FR-04-002, FR-04-007, FR-X-005, FR-X-007 | Rapid pointer sweeps avoid request storms; concurrent uncached requests coalesce to 1 generation; full keyboard flow (`Tab`/`Enter`/`Escape`) and XSS/KaTeX sanitization hold. |
| E2E-15 | FR-02-002, FR-02-007, FR-02-008, FR-08-03, FR-14-003 | Duplicate upload, scanned/garbled PDF disclosure, mid-run cancel, M08 vision-quota caption fallback, and M14 prompt injection in untrusted repo README handled safely. |

## 8. Release gates and evaluation

V1: all P0 requirements M01–M06 and applicable shared rules pass, including E2E-01–06, E2E-11 (V1 scope), E2E-13, E2E-14 and ingestion cases in E2E-15. V2: V1 regression plus M07–M10, E2E-07–08 and M08 fallback in E2E-15. V3: previous regression plus M11–M14, E2E-09–11 and M14 check in E2E-15. V4 requires separate approval and E2E-12. P1 deferrals require documented owner approval.

Use PRD targets: technical term precision ≥85%, retrieval Recall@5 ≥85%, citation correctness ≥95%, answer faithfulness ≥90%, cached hover API p95 ≤300 ms, agent task success ≥90% (V2/V3), paid API spend zero. Define annotation methodology, frozen test corpus (minimum sample size N), model/version, quantitative thresholds (scanned/garbled detection, staleness days), zero-paid-API deterministic/rubric scoring protocol, denominator and environment in evaluation strategy; these are targets, not actual measurements. Add extraction fidelity, recall, abstention, learning outcomes, uncached latency, token consumption, task completion time, usability check and accessibility checks. Unit, integration, browser E2E and adversarial tests required. No release claim without recorded evidence.

## 9. Traceability and change control

FR-01 through FR-15 map directly to PRD M01–M15. FR-X applies across modules. Implementation tasks must cite IDs and add corresponding test IDs. Changes affecting cost, scope, privacy or release gates require owner approval and versioned PRD/FRD updates. Technical architecture, schemas, endpoints, exact model choices, deployment and UI design are next deliverables; do not implement from this document alone.

## 10. Antigravity review handoff

Canonical paths: `docs/FRD.md` alongside `docs/PRD.md`, with approved v1.1 decisions logged in `docs/DECISION_LOG.md`. This v1.1 FRD is approved as Ready for Technical Design; align `docs/TECHNICAL_DESIGN.md` against these v1.1 rules and complete Phase 01 parsing/quota spikes before beginning Phase 02 implementation. Check installed Antigravity model selector and quota per task; prefer available free-tier models. Official references: https://antigravity.google/docs/slash-commands/ and https://antigravity.google/docs/models/.
