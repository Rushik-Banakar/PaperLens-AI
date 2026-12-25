# POC-03: LLM Provider Validation & Free-Tier Quota Report

**Task:** `T-01-03` (`POC-03`) | **Date:** 16 December 2026 | **Status:** **BLOCKED (Groq & Ollama Verified; Live Gemini Unverified — Missing Credentials)**  
**Authoritative References:** [`docs/IMPLEMENTATION_ROADMAP.md`](../IMPLEMENTATION_ROADMAP.md), [`docs/TECHNICAL_DESIGN.md`](../TECHNICAL_DESIGN.md) (Sec 9), [`docs/SYSTEM_ARCHITECTURE.md`](../SYSTEM_ARCHITECTURE.md), [`docs/DATABASE_DESIGN.md`](../DATABASE_DESIGN.md) (`quota_windows`, `usage_ledger`, `consent_events`), [`docs/DECISION_LOG.md`](../DECISION_LOG.md) (`ADR-005`, `ADR-017`)

---

## 1. Executive Verification Summary

| Provider / Component | Execution Status | Paid Spend | Key Verified Finding |
|---|---|---:|---|
| **Groq Free Tier (Live API)** | **Verified** | `$0.00` | `11` active models (`openai/gpt-oss-20b`, `qwen/qwen3.8-27b`, `openai/gpt-oss-120b`); **`100` RPD & `8,000` TPM per model** (much lower than legacy assumptions); `qwen/qwen3.8-27b` (`335.61 ms`) and `gpt-oss-20b` (`reasoning_effort="low"`, `641.86 ms`) satisfy `8–10s` hover SLA; **`0` vision models available**. |
| **Gemini Free Tier (Live API)** | **BLOCKED (Not Executed)** | `$0.00` | No `GEMINI_API_KEY`, `GOOGLE_API_KEY`, or `GOOGLE_AI_API_KEY` exists in User, Machine, or Process environment variables, nor `.env`. Live Gemini limits, structured output, streaming, and multimodal crop vision remain **unverified**. |
| **Ollama Local Hardware Check** | **Evaluated (No Model Pull)** | `$0.00` | Host has `12` logical CPUs, `15.69 GiB` total RAM, `2.11 GiB` free physical RAM under active load (`86%` used), `28.91 GiB` disk free, `0` discrete GPU, `ollama` binary absent. `7B+` Q4 models conflict with Docker + `Docling`; optional `1B–3B` text-only emergency fallback only. |

**Overall Verdict:** **`PARTIALLY VERIFIED / GEMINI DEFERRED (per PO Decision DEC-011)`**  
Do **not** mark `T-01-03` fully passed; Groq and Ollama checks passed, while Gemini-dependent LLM integration (`T-05-01`) and multimodal (`M08`) remain **blocked** until `GEMINI_API_KEY` is provided and live Gemini verification succeeds against [`evals/poc03/validate_providers.py`](../../evals/poc03/validate_providers.py).

---

## 2. Live Groq Free-Tier Validation (`2026-12-16`)

Executed minimal bounded requests (`<= 450` `max_completion_tokens`, tiny non-confidential Transformer prompt) via [`evals/poc03/validate_providers.py`](../../evals/poc03/validate_providers.py) reading `os.environ["GROQ_API_KEY"]` without printing credentials.

### 2.1 Active Catalog Discovery (`GET /openai/v1/models` -> `200 OK`, `389.58 ms`)
Groq returned `11` active models for this free-tier account. Legacy Llama 3.1/3.3 and Llama-4 Scout models previously assumed in early drafts were **not present** in `/models`:

| Model ID | Owner | Context Window | Max Completion | Role Suitability |
|---|---|---:|---:|---|
| `qwen/qwen3.8-27b` | Alibaba Cloud | `131,072` | `16,384` | **Best V1 Hover (`M04`) & JSON candidate** (`335.6 ms`, zero wasted reasoning tokens) |
| `openai/gpt-oss-20b` | OpenAI | `131,072` | `65,536` | Fast reasoning, SSE, & tool calling (**requires `reasoning_effort="low"`** + `max_completion_tokens >= 400`) |
| `openai/gpt-oss-120b` | OpenAI | `131,072` | `65,536` | Complex `M05`/`M06` reasoning (**`8,000` TPM ceiling applies**) |
| `allam-2-7b` | SDAIA | `4,096` | `4,096` | Small fallback text |
| `openai/gpt-oss-safeguard-20b` | OpenAI | `131,072` | `65,536` | Safety classification |
| `meta-llama/llama-prompt-guard-2-22m` / `86m` | Meta | `512` | `512` | Auxiliary prompt-injection classifier (`M05`) |
| `whisper-large-v3` / `whisper-large-v3-turbo` | OpenAI | `448` | `448` | Audio STT (deferred `V4` `M15`) |
| `canopylabs/orpheus-v1-english` / `arabic-saudi` | Canopy Labs | `4,000` | `50,000` | Audio TTS (deferred `V4` `M15`) |

- **Vision / Multimodal Models Listed:** **`0` (`[]`)**. Groq free tier currently cannot serve `V2 M08` visual figure cropping.

### 2.2 Account-Specific Rate-Limit Headers (Measured Live)
Inspecting `x-ratelimit-*` headers across consecutive requests proved that this Groq free account enforces **independent per-model quotas** far tighter than historical documentation assumptions:
- **`x-ratelimit-limit-requests`:** **`100` requests/day (RPD) per model** (each request added `14m24s` = `24h / 100` to `x-ratelimit-reset-requests`).
- **`x-ratelimit-limit-tokens`:** **`8,000` tokens/minute (TPM) per model** across `openai/gpt-oss-20b`, `openai/gpt-oss-120b`, and `qwen/qwen3.8-27b`.
- **Implication for `ModelGateway` (`T-05-01` & `T-06-04`):** `M06` summary map-reduce chunks previously sized at `3,500–4,000` input tokens/call sit perilously close to Groq's `8,000 TPM` ceiling under rapid sequential calls (`<= 1–2` calls/min!). Production Groq calls **must** reserve conservative prompt + reasoning + completion tokens (`<= 2,200–2,800` input tokens/map call when running on Groq, or pace per `x-ratelimit-reset-tokens`), cache aggressively (`M04` Postgres cache), and reserve `qwen/qwen3.8-27b` + `openai/gpt-oss-20b` (`100 RPD` each) for interactive user requests rather than unconsented background jobs.

### 2.3 Measured Capabilities, Reasoning Token Trap & Latencies

| Capability / Probe | Model & Config | Status | Latency | Usage (`prompt + comp = total`, reasoning) | Finding |
|---|---|---:|---:|---|---|
| Structured JSON (`max_tokens=140`, Run 1) | `gpt-oss-20b` / `120b` (`json_object`) | **`400`** | — | Token quota still deducted (`566` tok) | **Critical catch:** `max_tokens=140` starved hidden reasoning (`>100` tokens) -> HTTP `400` failure! |
| Structured JSON (`max_completion_tokens=450`, default reasoning) | `openai/gpt-oss-20b` (`json_object`) | `200` | `973.18 ms` | `163 + 356 = 519` (`274` reasoning = `77%`!) | Succeeds cleanly, but default reasoning burns `3.5x` completion quota |
| **Structured JSON (`json_schema`, `reasoning_effort="low"`)** | `openai/gpt-oss-20b` | **`200`** | **`641.86 ms`** | `212 + 86 = 298` (`8` reasoning) | Schema-valid `100%`; `7x` lower latency than `8s` hover ceiling |
| Structured JSON (`json_schema`, `reasoning_effort="low"`) | `openai/gpt-oss-120b` | `200` | `800.10 ms` | `212 + 136 = 348` (`25` reasoning) | Schema-valid `100%`; sub-1s |
| **Structured JSON (`json_object`)** | **`qwen/qwen3.8-27b`** | **`200`** | **`335.61 ms`** | `77 + 73 = 150` (`0` reasoning waste) | **Fastest & cheapest** (`335 ms`, `2.0x`–`3.5x` fewer tokens!) |
| **Streaming SSE** (`include_usage=True`, `max_tokens=100` vs `450`) | `gpt-oss-20b` | `200` | Run 1: `0` visible chars; Run 2 (`low`): `content_ttft=560.73 ms`, `total=631.87 ms` | Run 2: `88 + 83 = 171` (`5` reasoning) | Run 1 spent `98/100` tokens thinking (`text_preview=""`)! Always set `reasoning_effort="low"` + `>= 400` completion budget, parse final `x_groq.usage` |
| **Tool Calling** (`tools=[retrieve_paper_chunks]`) | `openai/gpt-oss-20b` | **`200`** | **`529.05 ms`** | `147 + 58 = 205` (`25` reasoning) | Valid structured `tool_calls` emitted reliably |
| **Fallback & Timeout Guard** | Invalid `404` -> `qwen/qwen3.8-27b` + `0.005s` timeout probe | **`200` / `URLError`** | Fallback `322.24 ms` | Tracked cleanly | Compatible fallback & tight socket deadline abort both verified |

### 2.4 Offline Quota, `429 Retry-After` & Consent Guard Verification (`test_quota_guard.py`)
Validated deterministically (`$0.00`, `exit 0`): `estimate_conservative_tokens()` (`~3.5 chars/tok` + reasoning allowance `= 1,450` tok on `3,500`-char prompt), `Retry-After` / `x-ratelimit-reset-tokens` capped backoff parsing, `CONSENT_REQUIRED` block when unconsented, `QUOTA_EXHAUSTED` rejection on `8,000 TPM` window exhaustion, paid-model `RuntimeError` rejection, and `M08` vision-capability filtering to Gemini-capable entries.

---

## 3. Gemini Free-Tier Verification Status (**BLOCKED**)

- **Observed State:** Checked `Process` env plus Windows `User` (`HKCU\Environment`) and `Machine` Registry directly (`GEMINI_API_KEY`, `GOOGLE_API_KEY`, `GOOGLE_AI_API_KEY`) -> all `False` (only `GROQ_API_KEY` and `STITCH_API_KEY` exist in `User`, plus `OPENAI_API_KEY` and `GROQ_API_KEY` in `Machine`). Checked `.env` existence (`Test-Path .env`) -> `False`.
- **Unverified / Blocked Items:**
  1. Actual account-level free-tier Gemini models (`gemini-2.5-flash`, `gemini-2.5-flash-lite`) `RPM`/`TPM`/`RPD` limits and `Retry-After` headers.
  2. Live Gemini JSON schema structured output, SSE streaming token usage chunking, and function calling.
  3. Live Gemini multimodal crop vision (`M08` — `150–200 DPI` crop analysis), which is **strictly required** because Groq free tier provides **zero** active vision models.
- **Exact Unblock Action:** Ensure your free Google AI Studio key (`$0` billing disabled) is saved persistently to Windows User Registry (either click **OK** on *both* Windows Environment Variables dialogs or run `[Environment]::SetEnvironmentVariable("GEMINI_API_KEY", "<your-key>", "User")` in PowerShell; **never** commit to Git), then run `python evals/poc03/validate_providers.py --gemini-only` (`validate_gemini()` already probes `/models`, structured JSON, SSE streaming, tool calling, vision, and timeout while preserving existing Groq results).

---

## 4. Ollama Local Hardware Feasibility Assessment

Evaluated directly against observed host telemetry without pulling multi-GB weights:
- **Measured Host Environment:** `12` logical CPU threads (`x86_64`), **`15.69 GiB` total RAM**, **`2.11 GiB` available physical RAM** (`86%` memory load during active dev session), **`28.91 GiB` free disk on `C:`**, **no discrete GPU**, and **`ollama` binary not installed**.
- **PaperLens AI Concurrency Baseline:**
  - `POC-01` `Docling` parser container: ~`1.8–2.1 GiB` RAM (OOM-killed below `2 GiB`).
  - `POC-02` `FastEmbed` + `MiniLM` container: `495 MiB` RSS.
  - `PostgreSQL 16` + `Next.js` + `FastAPI`: ~`0.6–1.0 GiB`.
  - Combined V1 Docker stack peak: **`~3.0–3.6 GiB` RAM** inside WSL2 alongside Windows OS (~`8–10 GiB`).

| Ollama Tier | Weight + KV RAM | Feasibility on Current `15.69 GiB` CPU Host | Verdict |
|---|---:|---|---|
| **7B–8B Q4** (e.g., Llama-3 8B / Qwen2.5 7B) | `~5.0–6.2 GiB` | **Incompatible concurrently** with Docker + `Docling` (`~2.1 GiB` typical free headroom -> severe swapping/OOM + slow CPU tok/s breaching `8–10s` hover SLA) | **Not Recommended in V1** |
| **1B–3B Q4** (e.g., `qwen2.5:1.5b`, `llama3.2:1b`) | `~1.2–2.2 GiB` | Fits only when heavy `Docling` ingestion isn't running (`~15–25s` slower CPU synthesis) | **Optional Expert Fallback Only** |

**Recommendation:** Keep **Ollama strictly optional** (`ADR-005` / `ADR-017`). Do **not** auto-install or bundle multi-GB Ollama weights into default `docker-compose.yml`.

---

## 5. Privacy, Consent & Data-Handling Constraints

- **Consent Enforcement (`FR-X-006` / `DEC-006`):** Every outbound Groq/Gemini call in V1 (`M04` uncached hover, `M03` lazy simplification, `M05` RAG, `M06` summary) **must** check the latest `consent_events` (`external_ai_consent = TRUE`). Declining consent leaves PDF viewing, `My Notes`, and offline `POC-02` hybrid search `100%` functional.
- **Provider Retention Disclosure:** Free-tier hosted endpoints (Groq Cloud, Google AI Studio free tier) apply provider-side API terms that may include transient request logging or training depending on account plan; document clearly in `S02`/`S04` consent copy and never route user `.env`/credentials or unrequested background jobs to hosted APIs.
- **Zero-Paid-API Guarantee (`ADR-017`):** Every model entry in `ModelGateway` must carry `tier="free"` / `max_cost_usd=0.0` metadata and disable external billing endpoints at initialization (`$0.00` spent in `POC-03`).

---

## 6. Evidence Artifacts

- Scripts: [`evals/poc03/validate_providers.py`](../../evals/poc03/validate_providers.py), [`evals/poc03/test_quota_guard.py`](../../evals/poc03/test_quota_guard.py)
- Gitignored Raw Run Output: `.eval_cache/poc03/poc03_results.json`
