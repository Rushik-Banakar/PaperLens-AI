# PaperLens AI — Google Stitch Design Mapping

**Version:** 1.0 | **Date:** 15 December 2026 | **Status:** Verified via Native Stitch MCP  
**Aligned Baseline:** [`docs/PRD.md`](./PRD.md) (v1.1), [`docs/FRD.md`](./FRD.md) (v1.1)

---

## 1. Stitch Project & Design System Metadata

| Property | Verified Value |
| :--- | :--- |
| **Stitch Project Title** | `PaperLens AI Design System` |
| **Stitch Project ID** | `4662369444299731621` |
| **Project Resource Name** | `projects/4662369444299731621` |
| **Project Type / Origin** | `DESIGN_V2` / `WEB` |
| **Visibility / Access Type** | `PRIVATE` / `RESTRICTED` (`userRole: OWNER`) |
| **Data Boundary** | `CONSUMER_3P` |
| **Created / Updated (UTC)** | `2026-12-15T11:51:28.998636Z` / `2026-12-15T12:38:42.752324Z` |
| **Design System Asset Name** | `assets/canvas_node_node_14182145310409403413` |
| **Design System Display Name** | `PaperLens AI — Design System` |
| **Canvas Design System Instance** | `node_14182145310409403413` (`960 x 1440`, `DESIGN_SYSTEM_INSTANCE`) |
| **Total UI Screens** | `24` (`S01`–`S24`, all `DESKTOP` / `DESIGN`) |
| **Project Thumbnail File** | `projects/4662369444299731621/files/18422993689292445765` (`512x512` `image/jpeg`) |
| **MCP Endpoint (Configured)** | `https://stitch.googleapis.com/mcp` (Streamable HTTP, global `~/.gemini/config/mcp_config.json`) |

> **Important Note on `designTheme` vs `list_design_systems`:**  
> `list_projects` and `get_project` return `"designTheme": {}` for this `DESIGN_V2` project. All authoritative colors, typography scales, spacing, radii, motion tokens, design constraints, and canonical HTML components live inside **`list_design_systems`** (`assets/canvas_node_node_14182145310409403413` -> `theme.designMd` and `theme.manifestJson`) and inside each downloaded screen's `<script id="tailwind-config">` block.

---

## 2. Verified Design Data Accessibility

Verified natively in Antigravity on 15 December 2026 via `list_projects`, `get_project`, `list_design_systems`, `list_screens`, `get_screen` (`S05`, `S09`, `S10`), and `download_file`:

| Capability | Status | Native Retrieval Details |
| :--- | :--- | :--- |
| **Frontend Reference Code** | Available | `download_file` on each screen's `htmlCode.name` (`projects/4662369444299731621/files/<screen_id>`) returns complete standalone HTML5 + inline Tailwind CDN config + Lucide icon markup + semantic ARIA + interactive vanilla JS previews (`S05`: 47,771 B, `S09`: 48,926 B, `S10`: 47,370 B JSON payloads). |
| **Design System Metadata** | Available | `list_design_systems(projectId="4662369444299731621")` returns full `theme.designMd` specification and structured `theme.manifestJson` (`version: 1`, `identity`, `tokens`, `components`). |
| **Color Palette** | Available | Defined in `list_design_systems` (`designMd` YAML + `manifestJson.tokens.colors`) and replicated in `<script id="tailwind-config">` of every screen HTML. |
| **Typography** | Available | Defined in `list_design_systems` (`Inter`, `Source Serif 4`, `Source Code Pro` scales across `display-lg` to `mono-sm`) and loaded in every screen HTML. |
| **Layout Information** | Available | Viewport `width`/`height` and `deviceType` in `list_screens` / `get_screen`; canvas instance positions (`x`, `width`, `height`) in `get_project.screenInstances`; structural shell specs (`240px`/`64px` sidebar in `designMd`, `224px` / `w-56` collapsible sidebar and `320px` / `w-80` assistant panel in `S05`/`S09` HTML, `56px` / `h-14` header, `max-w-3xl` article measure, `4px`/`8px` grid) in `designMd` + HTML. |
| **Component Styling** | Available | Canonical component sticker sheets in `manifestJson.components` (`button`, `card`, `input-field`, `tabs`, `typography`) plus per-screen Tailwind utility classes and `data-component-*` / `data-design-text-token` attributes. |
| **Screen Screenshots** | Partial (Project Thumbnail Only) | `list_screens` and `get_screen` return `"screenshot": {}` (empty) for individual screens in this `DESIGN_V2` project; no per-screen `screenshot.name` exists. Only the project-level `thumbnailScreenshot` (`projects/4662369444299731621/files/18422993689292445765`, `512x512` `image/jpeg`) is downloadable via `download_file`. For visual inspection of individual screens, render the downloaded `htmlCode` locally (e.g., headless Chrome/Playwright) or view in Stitch Web UI. |

---

## 3. Complete 24-Screen Inventory & Module/Release Mapping

Release definitions follow `docs/PRD.md` v1.1 (`V1 — MVP: M01–M06`, `V2 — Research intelligence: M07–M10`, `V3 — Personalized learning: M11–M14`, `V4 — Future / Deferred: M15`).

| # | Screen Name (`title`) | Actual Screen ID | Resource Name (`projects/4662369444299731621/screens/...`) | Viewport (`W x H`) | Associated Functional Modules & Requirement Refs | Release Priority |
| :-: | :--- | :--- | :--- | :---: | :--- | :--- |
| 1 | `S01: Landing Page` | `node_607602047947090902` | `node_607602047947090902` | `1440 x 2273` | **M01** (visitor entry, sign-in/register CTA), Shared `FR-X-006` | **V1 — MVP** |
| 2 | `S02: Sign In` | `node_6319560559635990481` | `node_6319560559635990481` | `1440 x 1024` | **M01** (`FR-01-001` JWT/cookie auth, safe errors, throttling) | **V1 — MVP** |
| 3 | `S03: Create Account` | `node_5665453741250473814` | `node_5665453741250473814` | `1440 x 1024` | **M01** (`FR-01-001` account registration), Shared `FR-X-006` | **V1 — MVP** |
| 4 | `S04: User Onboarding` | `node_10901487469396580304` | `node_10901487469396580304` | `1440 x 1024` | **M01** (`FR-01-003` initial proficiency selection), Shared `FR-X-006` (external AI processing consent) | **V1 — MVP** |
| 5 | `S05: Research Dashboard` | `node_12771572620551816183` | `node_12771572620551816183` | `1440 x 1449` | **M01** (`FR-01-002` personal dashboard, continue reading, recent papers, `FR-01-004` resume position) | **V1 — MVP** *(hide unimplemented V2/V3 sidebar routes in V1 per `FR-01-002`)* |
| 6 | `S06: Research Library` | `node_15753652733122628793` | `node_15753652733122628793` | `1440 x 1024` | **M01** (`FR-01-002` search/filter owned papers, `FR-01-005` delete paper), **M02** (status indicators) | **V1 — MVP** |
| 7 | `S07: Upload Research Paper` | `node_15975496332771853961` | `node_15975496332771853961` | `1440 x 1024` | **M02** (`FR-02-001` PDF upload / public arXiv URL import, `FR-02-002` duplicate & version check) | **V1 — MVP** |
| 8 | `S08: Research Paper Processing Status` | `node_6729902151092646876` | `node_6729902151092646876` | `1440 x 1049` | **M02** (`FR-02-003` queued/processing/ready/partial/failed states, `FR-02-007` cancel/retry, `FR-02-008` unsupported scan/encoding alert) | **V1 — MVP** |
| 9 | `S09: AI-Enhanced Research Reader` | `node_1151429652638764516` | `node_1151429652638764516` | `1440 x 2125` | **M03** (`FR-03-001`–`FR-03-006` 3-pane reader, Original/Enhanced/Simplified modes, TOC, PDF view, inline assets), **M04** (`FR-04-001` highlights), **M05** (`FR-05-001`–`FR-05-006` contextual assistant sidebar) | **V1 — MVP** |
| 10 | `S10: Technical Concept Hover Popup` | `node_15042165961861637902` | `node_15042165961861637902` | `1440 x 1280` | **M04** (`FR-04-001`–`FR-04-008` signature hover/click/keyboard concept popover, Beginner/Intermediate/Advanced tabs, cached/loading/unavailable states, prerequisite breadcrumb, save/report), **M03**, **M12** (V3 adaptation) | **V1 — MVP** *(signature feature; enhanced by M12 in V3)* |
| 11 | `S11: Expanded Research AI Assistant` | `node_16263326823549738926` | `node_16263326823549738926` | `1440 x 1024` | **M05** (`FR-05-001`–`FR-05-006` multi-turn grounded Q&A, Paper Only / Paper + Sources scope, streaming & cancellation, clickable citations, thread history) | **V1 — MVP** |
| 12 | `S12: Research Paper Summary` | `node_3854442989515076853` | `node_3854442989515076853` | `1440 x 2604` | **M06** (`FR-06-001`–`FR-06-004` lazy structured breakdown, section summaries, benchmark context, cached regeneration) | **V1 — MVP** |
| 13 | `S13: Mathematical Equation Explorer` | `node_4187153954026183553` | `node_4187153954026183553` | `1280 x 2154` | **M07** (`FR-07-001`–`FR-07-003` symbol breakdown, justified derivation, AST-sandboxed SymPy/NumPy numerical examples), **M08** (optional vision-to-LaTeX) | **V2 — Research intelligence** |
| 14 | `S14: Figure and Architecture Explorer` | `node_2865423438267127419` | `node_2865423438267127419` | `1280 x 1432` | **M08** (`FR-08-001`–`FR-08-003` bbox crop diagram/architecture & table/graph analysis, caption-only fallback) | **V2 — Research intelligence** |
| 15 | `S15: Research Paper Discovery` | `node_15029379594186383007` | `node_15029379594186383007` | `1280 x 1771` | **M09** (`FR-09-001`–`FR-09-004` academic search, related/prerequisite paper recommendations, lawful import to **M02**) | **V2 — Research intelligence** |
| 16 | `S16: Multi-Paper Research Comparison` | `node_2749305536608582461` | `node_2749305536608582461` | `1280 x 2080` | **M10** (`FR-10-001`–`FR-10-004` 2–5 paper selection, cross-paper Q&A, structured comparison matrix, benchmark incompatibility & conflict flags, saved reports) | **V2 — Research intelligence** |
| 17 | `S17: Adaptive Concept Knowledge Graph` | `node_7067719852324786975` | `node_7067719852324786975` | `1280 x 1171` | **M11** (`FR-11-001`–`FR-11-004` bounded neighborhood graph, cycle-safe traversal, AI vs verified edge labels, learning paths, status sync with **M12**) | **V3 — Personalized learning** |
| 18 | `S18: Study Center` | `node_17337659718496643575` | `node_17337659718496643575` | `1280 x 1367` | **M13** (`FR-13-001`–`FR-13-004` study hub), **M12** (revision recommendations) | **V3 — Personalized learning** *(hidden in V1 per `FR-01-002`)* |
| 19 | `S19: My Notes and Bookmarks` | `node_5966292161548788709` | `node_5966292161548788709` | `1280 x 1052` | **M01** (`FR-01-004` bookmarks), **M03** (`FR-03-005`, `FR-03-007` V1 My Notes), **M04** (`FR-04-008` saved explanations), **M13** (`FR-13-001` V3 structured notes & Markdown export) | **V1 — MVP (notes & bookmarks)** / **V3 extended (AI structured notes & export)** |
| 20 | `S20: Flashcards and Assessments` | `node_9542098805968726815` | `node_9542098805968726815` | `1280 x 1024` | **M13** (`FR-13-001`–`FR-13-004` flashcards, SM-2 review, MCQ/cloze/rubric quizzes), **M12** (`FR-12-003` validated mastery updates) | **V3 — Personalized learning** |
| 21 | `S21: Research-to-Code Workspace` | `node_9065377571073927200` | `node_9065377571073927200` | `1280 x 1550` | **M14** (`FR-14-001`–`FR-14-004` algorithm breakdown, pseudocode, AST-checked Python/PyTorch examples, tensor shapes, official repo discovery, validation plan) | **V3 — Personalized learning** |
| 22 | `S22: Learning Progress Dashboard` | `node_16278223656453544192` | `node_16278223656453544192` | `1280 x 1523` | **M13** (`FR-13-004` progress & SM-2 due cards), **M12** (`FR-12-001`–`FR-12-004` proficiency tracking), **M11** (`FR-11-003`) | **V3 — Personalized learning** *(hidden in V1 per `FR-01-002`)* |
| 23 | `S23: Profile and Settings` | `node_5102163491263688281` | `node_5102163491263688281` | `1280 x 2287` | **M01** (`FR-01-003`, `FR-01-005`), Shared (`FR-X-006` AI consent, `FR-X-008` deletion, `FR-X-011` redacted quota view), **M12** (`FR-12-001`–`FR-12-004` memory review/reset in V3) | **V1 — MVP (profile, consent, deletion)** / **V3 extended (`M12` memory controls)** |
| 24 | `S24: Voice Research Assistant` | `node_2508506420383765588` | `node_2508506420383765588` | `1280 x 1657` | **M15** (`FR-15-001`–`FR-15-004` speech recognition, streamed spoken answers, interruption, mic consent & retention) | **V4 — Future / Deferred** |

---

## 4. Available Native Stitch MCP Tools & Retrieval Workflows

The native `stitch` MCP server exposes **18 tools** (`6` read-only retrieval tools, `12` mutating/generative tools).

### Read-Only Retrieval Tools (Safe for Implementation Agents)

1. **`list_projects`** — Verify workspace project access (`{}`).
2. **`get_project`** — Fetch full canvas structure (`screenInstances`), `thumbnailScreenshot`, and visibility (`{"name": "projects/4662369444299731621"}`).
3. **`list_design_systems`** — Fetch `PaperLens AI — Design System` markdown guidelines (`theme.designMd`), JSON design tokens (`theme.manifestJson.tokens`), and component sticker sheets (`theme.manifestJson.components`) (`{"projectId": "4662369444299731621"}`).
4. **`list_screens`** — Retrieve all 24 screen titles, dimensions, and `htmlCode.name` resource IDs (`{"projectId": "4662369444299731621"}`).
5. **`get_screen`** — Inspect metadata and `htmlCode.name` for a specific screen (`{"name": "projects/4662369444299731621/screens/<screen_id>"}`).
6. **`download_file`** — Download raw HTML/Tailwind reference markup (`{"name": "projects/4662369444299731621/files/<screen_id>"}` -> `html` key) or image bytes (`image` base64 + `imageMetadata`) for file resources such as the project thumbnail.

### Mutating / Generative Tools (Prohibited Without Explicit User Request)

Do **not** invoke during application implementation: `create_project`, `update_project`, `delete_project`, `generate_screen_from_text`, `edit_screens`, `generate_variants`, `update_screen`, `create_design_system`, `update_design_system`, `apply_design_system`, `upload_design_md`, `create_design_system_from_design_md`.

---

## 5. Canonical Design Tokens Summary (Verified from `list_design_systems` & Screen HTML)

- **Light-First Academic Palette:** Background `#F8F9FB`, Surface `#FFFFFF`, Primary Text `#1F2937`, Secondary Text `#64748B`, Primary Slate Accent `#475569` (hover `#3A485B`, subtle `#EAF1FF`), Borders `#E2E8F0` (`border-strong: #C4C6CD`), Concept Highlight `#E8EEF5`, Semantic Success `#367A5D` (`#EBF5F0`), Semantic Error `#B45353` (`#FFEDEB`).
- **Typography:** UI chrome `Inter` (`display-lg` 36px, `headline-lg` 24px, `headline-md` 20px, `title-md` 16px, `body-md` 14px, `body-sm` 13px, `label-lg` 14px, `label-md`/`sm` 12px); academic reading `Source Serif 4` (`article-title` 32px, `article-h2` 22px, `article-body` 18px/30px, `article-caption` 14px); code/IDs/math metadata `Source Code Pro` (`mono-md` 14px, `mono-sm` 12px).
- **Shape, Elevation & Motion:** Strict `6px`/`8px` container radii (`4px` inline concept highlights); `1px solid #E2E8F0` flat surfaces with zero shadows (minimal `0 2px 8px rgba(15, 23, 42, 0.06)` only on transient overlays/popovers); `120ms` state transitions, `200ms` panel toggles, `150ms` popover entry honoring `prefers-reduced-motion`.
- **Mandatory Visual Constraints:** No gradients, no glassmorphism/blur, no neon accents, no decorative blobs/mascots, no oversized AI sparkle icons, no fabricated analytics.

---

## 6. Instructions for Future Coding Agents

1. **Always Fetch Screens Natively Before Building UI:**  
   When implementing any screen `S01`–`S24`, first run `get_screen` + `download_file` via the native `stitch` MCP server (`call_mcp_tool`) using the Screen ID in Section 3, and consult `list_design_systems` for shared tokens and component HTML (`components/button.html`, `card.html`, `input-field.html`, `tabs.html`, `typography.html`).
2. **Never Modify Stitch Designs During App Coding:**  
   Use only the 6 read-only Stitch MCP tools unless the user explicitly asks to alter Stitch designs.
3. **Translate Stitch HTML Prototypes into Production Next.js + React + TypeScript:**  
   Stitch outputs standalone HTML files with `cdn.tailwindcss.com`, `<script id="tailwind-config">`, CDN `lucide`, and inline `<script>` DOM handlers. Future agents **must**:
   - Port the Tailwind theme tokens (`colors`, `spacing`, `borderRadius`, `fontFamily`, `fontSize`, `transition*`) once into the Next.js Tailwind config / CSS variables.
   - Replace `unpkg.com/lucide` with `lucide-react` and CDN Google Fonts links with `next/font/google` (or self-hosted fonts).
   - Replace inline `<script>` DOM toggling with accessible React state, server/client boundaries, and real backend API contracts.
   - Note minor dimension differences between `designMd` prose and HTML prototypes (e.g., `designMd` cites `240px` sidebar / `360–400px` assistant panel, while `S05`/`S09` HTML uses `w-56` (`224px`) sidebar/TOC and `w-80` (`320px`) assistant panel): preserve consistent responsive shell proportions cleanly across the Next.js app layout.
4. **Enforce PRD/FRD Scope, Gating, and Trust Rules Over Mockup Placeholders:**  
   - **V1 Navigation Gating (`FR-01-002`):** `S05` includes sidebar items for `Discover Papers` (V2), `Knowledge Graph` (V3), `Study Center` (V3), and `Learning Progress` (V3). Do **not** render unimplemented V2/V3 routes as active in V1 builds.
   - **No Fabricated Data:** `S05` includes sample cards labeled `Illustrative sample statistics`. Never ship hardcoded stats; bind strictly to verified user-scoped API data or clear empty states.
   - **Signature `S10` Trigger Timing (`FR-04-002`):** `S10` demonstrates click toggling for static previewing. In the real application, open **cached** explanations on hover (~200 ms), click, touch, or keyboard activation, and trigger **uncached** LLM generation strictly on click, `Enter`, or sustained dwell (>=500 ms with client debounce), restoring focus on `Escape`/dismissal.
   - **AI Provenance & Security (`FR-X-003`, `FR-X-005`):** Maintain explicit distinction (`Not authored by ...`) for `Simplified` / AI explanations as shown in `S09`, enforce KaTeX `trust: false`, sanitize rendered HTML/Markdown, and disable PDF.js scripting.
5. **Credential Hygiene & Zero Paid APIs:**  
   Never read, copy, print, or commit `~/.gemini/config/mcp_config.json` or `STITCH_API_KEY` into the repository, logs, frontend bundle, or chat responses. Preserve the strict zero-paid-API constraint across all frontend and backend work.
