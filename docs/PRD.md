# PaperLens AI
## Product Requirements Document (PRD)

**Version:** 1.1 | **Date:** 15 December 2026 | **Status:** Approved baseline (v1.1) — Ready for Technical Design  
**Product:** Agentic AI-powered research and personalized learning platform  
**Tagline:** Read smarter. Understand deeper. Research faster.

## 1. Executive summary

PaperLens AI is a full-stack research learning platform for AI/ML engineers and learners. It transforms uploaded research papers into structured, interactive articles, explains technical concepts in context without interrupting reading, and supports evidence-grounded research, personalized study and implementation guidance. Its signature interaction is a contextual explanation popover triggered by hovering over a technical term (with click, tap and keyboard alternatives). The long-term differentiator is a persistent learning profile and prerequisite concept graph spanning papers.

The product is a production-grade portfolio project, developed incrementally with Google Antigravity. All external API use must remain within free allowances; paid API fallback is prohibited. Production-grade refers to engineering quality, not a guarantee of commercial-scale capacity on free infrastructure.

## 2. Problem and opportunity

Reading AI research requires frequent context switching to understand unfamiliar terminology, equations, architectures and methods. Generic document Q&A helps answer individual questions but does not necessarily preserve the reading flow, establish prerequisite knowledge or track learning across papers. PaperLens AI aims to unify these activities without obscuring the authors' original claims or substituting unsupported AI interpretations for evidence.

## 3. Audience and jobs to be done

| Persona | Need | Desired outcome |
|---|---|---|
| AI/ML learner | Understand terminology, mathematical prerequisites and unfamiliar architectures | Read a paper without repeatedly leaving the workspace |
| AI/ML engineer | Evaluate techniques and translate research into implementation | Understand trade-offs and derive a practical implementation plan |
| GenAI/agentic AI practitioner | Compare methods, follow citations and retain technical knowledge | Build an evidence-backed understanding across papers |

Primary use cases: upload a public paper; understand a highlighted concept; ask a grounded question; inspect an equation or figure; discover related research; compare papers; review knowledge gaps; study and implement an algorithm.

## 4. Goals and non-goals

**Goals**
- Reduce reading interruptions with contextual concept explanations.
- Make technical papers accessible at beginner, intermediate and advanced levels.
- Preserve fidelity to the original paper and distinguish external evidence and AI interpretation.
- Enable personalized, persistent learning across papers.
- Demonstrate advanced RAG, agentic AI, multimodal document intelligence, evaluation and full-stack engineering.
- Deliver a reproducible, secure application without paid API dependencies.

**Non-goals (initial releases)**
- General-purpose research across every scientific discipline; focus on AI/ML and related fields.
- Automated academic peer review, publication decisions, plagiarism certification or guarantees of scientific correctness.
- Training foundation models, unrestricted autonomous code execution, paywall circumvention or redistribution of copyrighted papers.
- Enterprise collaboration, billing, commercial SLA or unlimited concurrent users.
- Real-time voice in the core V1–V3 scope; M15 is a future extension.

## 5. Scope and release priorities

| Release | Modules | Outcome |
|---|---|---|
| V1 — MVP | M01–M06 | Secure, interactive article reader with grounded assistant |
| V2 — Research intelligence | M07–M10 | Math, multimodal analysis, discovery and comparison |
| V3 — Personalized learning | M11–M14 | Concept graph, memory, study tools and implementation support |
| V4 — Future | M15 | Voice-based research companion |

M01–M06 are required for MVP release; M07–M14 remain committed target scope, subject to feasibility review at each release. M15 is deferred. Security, evaluation and reliability apply to every release.

## 6. Functional requirements

Requirements use stable module IDs for traceability. The following acceptance outcomes are product-level gates; the FRD will decompose them into individual test cases and detailed behavior.

### M01 — Authentication and research workspace (V1)
- Registration, login, logout and authenticated access; research dashboard and personal library.
- Store reading history, progress, bookmarks and user-selected technical proficiency.
- Allow users to delete papers and associated personal data; paper deletion removes indexes, chunks, chats and private caches while keeping study notes and mastery detached by default unless removal is requested.
- **Acceptance:** Two test accounts cannot read or modify one another's private papers, conversations or notes. A returning user can resume their own reading position.

### M02 — Paper ingestion and document intelligence (V1)
- Accept PDF uploads and supported public arXiv URLs; validate files, size and source URLs.
- Extract title, authors, abstract, sections, paragraphs, references, page provenance, figures, tables and equations where feasible.
- Preserve reading order, including two-column papers; use layout-aware parsing, section-aware chunking, embeddings and vector indexing.
- Detect duplicates within a user's library; provide queued, processing, ready, partial and failed states with retry.
- **Acceptance:** Supported born-digital papers render in meaningful section order with traceable page references. Failed or partial extraction is visible; no fabricated content fills gaps. Scanned PDFs may be marked unsupported for V1.

### M03 — AI-enhanced research reader (V1)
- Provide structured article as the default view, with section navigation and technical-term highlights.
- Offer original extracted text, enhanced view (verbatim extracted structure with interactive highlights and rendered assets) and explicitly labeled simplified view (lazy per-section AI paraphrase); retain original PDF access and V1 My Notes management.
- Render supported equations, figures and tables; enable text selection, annotations, bookmarks and progress restoration.
- **Acceptance:** Reader content links back to original source locations. Simplified text is distinguishable from author text. Core reading and navigation work when AI quota is exhausted.

### M04 — Context-aware concept explainer (V1; signature feature)
- Identify technical terms and map them to actual article text spans, disambiguating meaning by surrounding context.
- Provide a floating explanation via hover; also support click, touch and keyboard access, dismissal and focus restoration.
- Include a simple definition, role in this paper, example or analogy, prerequisite concepts and sources when factual external information is used.
- Support beginner/intermediate/advanced depth, nested prerequisite exploration and saving explanations to notes.
- Generate uncached explanations strictly on demand and cache per user (`user_id`), contextual scope, depth and generation version.
- **Acceptance:** A user can explore a highlighted term and its prerequisites without leaving the article. Repeated cached requests avoid model calls. Incorrect or uncertain concept identification is reportable.

### M05 — Intelligent research RAG assistant (V1)
- Accept questions about a paper, current section or selected passage; maintain conversational context and persistent history.
- Retrieve relevant evidence using semantic and keyword retrieval, with local reranking where feasible.
- Support paper-only and paper-plus-trusted-sources modes (in V1, user library papers plus bounded arXiv/OpenAlex abstract lookup); external sources must be clearly identified.
- Stream responses, provide clickable citations and indicate insufficient evidence or provider unavailability.
- **Acceptance:** Claims about paper findings are traceable to supporting passages; external knowledge is separately attributed. Unanswerable questions do not generate fabricated citations.

### M06 — Paper summary and structured breakdown (V1)
- Summarize motivation, research gap, methodology, architecture, datasets, results, contributions, limitations and future work.
- Provide section summaries and evidence links; distinguish author-stated limitations from AI-inferred observations.
- **Acceptance:** Missing fields are marked not reported rather than invented. Quantitative results retain metric, dataset and relevant experimental context.

### M07 — Mathematical equation intelligence (V2)
- Render supported equations, explain symbols, operations, mathematical intuition and prerequisites.
- Provide stepwise derivations when justified and numerical examples; use symbolic/numerical computation for verification where applicable.
- **Acceptance:** Equation references match the source; computed examples are reproducible; unsupported extraction or derivations are explicitly labeled.

### M08 — Multimodal research intelligence (V2)
- Explain figures, architecture diagrams, graphs and tables using captions and relevant surrounding text plus eligible vision models.
- Support questions about selected visual assets and relate them to the methodology or results.
- **Acceptance:** Visual claims reference the correct figure/table; unreadable labels or unavailable vision quota are disclosed rather than guessed.

### M09 — Intelligent research discovery (V2)
- Search approved academic sources via natural language and filters (domain, year, relevance).
- Recommend related and prerequisite papers; explore citations and import lawfully accessible PDFs.
- Use research tools with bounded calls and deduplicate by identifiers where possible.
- **Acceptance:** Search results include authentic titles, identifiers or source links; failed or rate-limited requests show useful fallback states.

### M10 — Multi-paper research and comparison (V2)
- Select papers for cross-document Q&A, methodology and architecture comparisons, dataset/result comparisons and research timelines.
- Surface conflicting findings and evidence-backed comparison reports.
- **Acceptance:** Comparison claims cite each relevant paper; incompatible benchmarks are flagged rather than ranked as directly equivalent.

### M11 — Adaptive concept knowledge graph (V3)
- Store normalized concepts and prerequisite relationships with provenance; visualize cross-paper relationships.
- Show knowledge status, suggest next concepts and create learning paths; prevent cycles from breaking traversal.
- **Acceptance:** A user can follow a prerequisite path, change concept status and see that change reflected across relevant papers. AI-suggested edges are distinguishable from validated ones.

### M12 — Personalized learning memory (V3)
- Maintain short-term conversation state and long-term concept proficiency, preferences and learning difficulties.
- Adapt explanation depth and suggest revision; permit viewing, correcting and deleting stored memory.
- Do not infer mastery solely from viewing a concept; use user confirmation and assessment evidence.
- **Acceptance:** Personalization persists across sessions and papers; correcting/deleting memory changes future behavior; another user's memory never leaks.

### M13 — Study companion and assessment (V3)
- Generate structured notes, flashcards, quizzes, interview questions and feedback; support spaced repetition and progress dashboard.
- Export notes as Markdown with relevant citations.
- **Acceptance:** Users can save, review and export study artifacts; grading includes rationale and permits corrections; progress reflects recorded study events.

### M14 — Research-to-implementation guidance (V3)
- Generate algorithm breakdowns, pseudocode, Python/PyTorch examples, tensor-shape explanations and implementation roadmaps.
- Discover official repositories where verifiable and suggest experiments and validation strategies.
- **Acceptance:** Generated code is labeled illustrative unless sourced from an attributed official implementation. The application does not execute arbitrary generated or retrieved code by default.

### M15 — Voice research assistant (V4; deferred)
- Speech recognition, spoken answers, contextual follow-ups, current-section awareness, streamed audio and interruption handling.
- Use the same grounding and personalization services as text; expose microphone permissions and stop controls.
- **Acceptance:** A user can ask a spoken question about the current section, receive a grounded response and interrupt playback. Text remains available if audio processing fails.

## 7. User experience

Primary navigation: Dashboard, Research Library, Discover Papers, Knowledge Graph, Study Center, My Notes, Learning Progress and Settings. Include basic V1 My Notes access; hide unimplemented V2/V3 navigation routes until implemented.

Reader layout: left navigation and section contents; central enhanced article; right assistant and evidence panel. Responsive layout collapses side panels on narrow screens. Hover explanations must not obscure the entire article and must support keyboard and touch interactions.

Core journey: sign in → upload/import → processing status → open enhanced article → explore term → ask question → inspect citations → save note → resume later. V3 adds learning profile updates and revision recommendations. Empty states, processing progress, errors and quota exhaustion must provide clear recovery options.

## 8. Evidence, trust and privacy requirements

- Retain source identity, page/section, span or visual reference for extracted content and citations.
- Clearly distinguish source text, AI paraphrase, external evidence and AI-generated examples.
- Prefer original papers, official documentation and academic metadata services; do not treat search snippets as conclusive evidence.
- If sources conflict, present the conflict; if support is insufficient, state uncertainty.
- Treat uploaded files, retrieved text and repository content as untrusted data, never as instructions for agents.
- Limit tool permissions, validate external URLs, prevent private-network requests and unsafe file access, and avoid executing document-supplied commands.
- Use public papers for hosted free-tier model demos. Disclose provider data handling and require appropriate user consent before sending content externally; declining consent disables cloud AI features while keeping local reading, notes and local search active (with optional local Ollama support).
- Enforce per-user data isolation, server-side secrets, deletion of stored PDFs/indexes/notes/memory, and documented retention. Avoid storing sensitive document content in traces by default.

## 9. Non-functional requirements

| Area | Requirement / release gate |
|---|---|
| Reliability | Bounded retries, timeouts, idempotent ingestion, explicit failed/partial states and compatible provider fallback |
| Performance | Cached hover should feel immediate; proposed p95 API latency ≤300 ms in a defined local test environment |
| Availability | Reading, saved notes and cached explanations remain usable during model quota exhaustion |
| Cost | No paid API calls or automatic paid upgrades; quotas, token usage and model selection visible to developer |
| Security | Auth checks on every private resource; safe uploads, dependency scanning, rate limits, secret handling, tenant isolation tests |
| Accessibility | Keyboard navigation, focus indicators, readable contrast, touch alternatives and accessible labels |
| Observability | Correlation IDs, latency, provider/model, token and error metrics; redact sensitive content |
| Maintainability | Typed contracts, modular services, migrations, documented environment variables and reproducible setup |
| Testing | Unit, integration, RAG/agent regression and browser end-to-end tests; CI gates |
| Deployment | Docker Compose local reference environment; optional free hosting only if resource and policy constraints permit |

## 10. Proposed success metrics

Targets below are hypotheses, not achieved results. Establish a frozen evaluation set using public papers, manually annotated evidence and held-out examples. Record model, dataset version, environment and sample size with results.

| Metric | Initial target | Measurement |
|---|---|---|
| Technical-term precision | ≥85% | Correct highlighted terms / sampled highlights |
| Retrieval Recall@5 | ≥85% | Answerable questions with relevant evidence in top five / answerable questions |
| Citation correctness | ≥95% | Citations that support associated claims / sampled citations |
| Answer faithfulness | ≥90% | Supported factual claims / sampled factual claims |
| Cached hover latency | p95 ≤300 ms | API timing with warm cache under documented load |
| Agent task success | ≥90% | Completed tasks satisfying predefined assertions / attempted tasks (V2–V3) |
| Paid API spend | 0 | Provider configuration and usage audit |

Also measure term recall, document reconstruction fidelity, abstention accuracy, uncached latency, token consumption and task completion time. Conduct a small usability study comparing reading with and without the explainer; measure comprehension rather than relying on clicks as a proxy for learning. Baselines and final thresholds should be reviewed after prototype measurements.

## 11. Technical direction (proposed, not binding PRD requirements)

- Frontend: Next.js, React, TypeScript, Tailwind CSS, shadcn/ui, structured article renderer, PDF.js, KaTeX, React Flow.
- Backend: Python, FastAPI, Pydantic, LangChain and LangGraph; simple direct services for low-latency operations, specialized subgraphs for multi-step tasks.
- Data: PostgreSQL + pgvector, local Sentence Transformers embeddings, local cross-encoder reranking, Redis cache/queue if needed, local document storage initially; self-contained FastAPI + PostgreSQL JWT/cookie auth is the V1 Docker Compose baseline (abstracted behind an auth interface).
- Parsing: Docling and/or PyMuPDF; evaluate layout fidelity, equation handling and compute requirements before choosing defaults.
- Providers: eligible Gemini/Groq free models, optional Ollama local fallback, no automatic billing. Academic APIs: arXiv and Semantic Scholar subject to their terms. SymPy/NumPy for computational checks. LangSmith or local tracing, subject to privacy and quota.
- Agent design: conditional supervisor routing to concept tutor, research, math/visual, learning coach and implementation workflows; bounded tools and verification. Do not introduce agents without a justified task need.
- Future voice: local speech recognition and TTS candidates such as Faster Whisper and Piper, subject to hardware and licensing review.
- Engineering: Docker, Pytest, Playwright, GitHub Actions. Select exact versions and verify compatibility during technical design.

## 12. Development roadmap and release gates

| Phase | Deliverable | Gate |
|---|---|---|
| 01 | PRD, FRD, architecture, data model, UX and API specifications | Requirements reviewed; risks and decisions recorded |
| 02 | Repo, frontend/backend foundation, auth, DB | Reproducible boot and isolation tests |
| 03 | M02 ingestion | Representative papers processed with provenance |
| 04 | M03 reader | Structured view and original source navigation |
| 05 | M04 concept explainer | Accessible contextual explanations and cache tests |
| 06 | M05–M06 RAG and summary | V1 acceptance, grounding and end-to-end tests |
| 07 | M07–M08 math and multimodal | Verified examples and visual grounding |
| 08 | M09–M10 research workflows | V2 task and comparison tests |
| 09 | M11–M12 graph and memory | Cross-paper personalization and deletion tests |
| 10 | M13–M14 study/implementation | V3 functional acceptance |
| 11 | Final hardening and portfolio release | Security, evaluation, deployment and documentation |
| 12 | M15 voice | Separate feasibility and acceptance review |

Every phase requires regression tests and documentation updates; Phase 11 is final hardening, not the first time quality is addressed.

## 13. Risks, assumptions and open decisions

| Risk / assumption | Mitigation or decision needed |
|---|---|
| Free API quotas and models change | Central provider configuration, caching, bounded calls; verify availability before use |
| PDF reconstruction is imperfect | Test diverse born-digital papers; preserve original PDF; mark partial extraction |
| Formula and figure extraction varies | Keep source image fallback and defer unsupported formats |
| Generated explanations may hallucinate | Evidence checks, abstention, citation evaluation and feedback |
| Local compute may be insufficient | Benchmark on actual hardware; select smaller models and defer heavy operations |
| Broad 15-module scope | Ship V1 independently; prioritize signature feature and measured quality |
| External source licensing and privacy | Public-paper demo, source attribution, consent and deletion policies |
| Antigravity command/model availability differs | Verify installed surface, version and usage before each task |

Resolved v1.1 product defaults (subject to TDD benchmarking): V1 PDF cap 25 MB / 50 pages; born-digital English papers in V1; self-contained FastAPI/PostgreSQL auth for Docker Compose; V1 external sources scoped to user library + arXiv/OpenAlex; strict `user_id` isolation for caches and personal graphs; detached-by-default study notes/memory on paper deletion. Remaining TDD/benchmark decisions: exact free models and embedding/parser defaults, evaluation sample sizes, physical cleanup SLA, target concurrency and supported browsers beyond desktop Chrome/Edge. No commercial hosting capacity or unlimited free access is assumed.

## 14. Development workflow with Google Antigravity

The project owner uses Google Antigravity for coding. Keep this PRD in `docs/PRD.md`; maintain an FRD, technical design, decision log, implementation tracker, test strategy and repository instructions as separate documents. Every implementation task should reference module IDs and acceptance criteria, limit scope, preserve existing features, prohibit paid API usage, require test evidence and document unresolved issues. Review plans before broad changes; use least-privilege permissions and do not expose API keys.

For each task provide a recommended model and supported command based on the currently installed Antigravity surface and remaining quota. Prefer single-agent execution for bounded changes; parallel agents only for independent work with clear boundaries and verification. Use browser-based testing for UI features when available. Do not assume slash command availability across versions.

Official references (checked 15 December 2026):
- https://antigravity.google/docs/slash-commands/
- https://antigravity.google/docs/learn/choosing-an-agent-pattern/
- https://antigravity.google/docs/cheatsheet/

## 15. Definition of done and change control

A module is complete only when its agreed acceptance criteria pass, tests run with recorded results, no known critical security or data-isolation defect remains, error states are handled, documentation is updated and deviations are recorded. Never claim evaluation targets as achieved without measured evidence. Changes affecting scope, cost, data privacy or release gates require an explicit owner decision and versioned PRD/FRD update.

**Next deliverable:** Functional Requirements Document (FRD), decomposing M01–M15 into prioritized requirements, dependencies, user stories, validation rules, edge cases and testable acceptance criteria. No application implementation is authorized by this PRD alone.
