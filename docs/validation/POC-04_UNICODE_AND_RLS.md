# POC-04: Unicode Code-Point / UTF-16 & PostgreSQL RLS Isolation Report

**Task:** `T-01-04` (`POC-04`) | **Date:** 16 December 2026 | **Status:** **POC-04 PASSED**  
**Authoritative References:** [`docs/IMPLEMENTATION_ROADMAP.md`](../IMPLEMENTATION_ROADMAP.md), [`docs/TECHNICAL_DESIGN.md`](../TECHNICAL_DESIGN.md) (Sec 6 & Sec 12), [`docs/DATABASE_DESIGN.md`](../DATABASE_DESIGN.md) (Sec 7 & Sec 8), [`docs/AI_EVALUATION_STRATEGY.md`](../AI_EVALUATION_STRATEGY.md), [`docs/DECISION_LOG.md`](../DECISION_LOG.md) (`ADR-002`, `ADR-006`, `ADR-018`)

---

## 1. Executive Summary

`POC-04` validated PaperLens AI's two core data-integrity boundaries:
1. **POC-04A (Unicode Span Integrity):** Canonical `NFC` + ligature + de-hyphenation normalization and `O(N)` Python code-point <-> JavaScript UTF-16 bidirectional span indexing cross-checked live against **Node.js `v24.13.0`**.
2. **POC-04B (Tenant Isolation & Pool Hygiene):** **PostgreSQL 16.16** `ENABLE` + `FORCE ROW LEVEL SECURITY`, non-privileged `app_runtime` (`NOBYPASSRLS NOINHERIT`), composite `(owner_id, paper_id)` foreign keys, and **SQLAlchemy `2.1.10`** (`psycopg[binary]==3.3.10`) `QueuePool` connection reuse under concurrent multi-user interleaving.

**Overall Verdict:** **POC-04 PASSED** (`0` UTF-16 span mismatches across `22/22` adversarial cases; `0` tenant leaks across `100/100` concurrent pooled transactions and all adversarial cross-owner DML probes).

---

## 2. POC-04A: Python Code-Point <-> JavaScript UTF-16 Round-Trip Results

### 2.1 Methodology (`evals/poc04/test_utf16_offsets.py`)
Python strings index Unicode **code points** (`len("𝑄") == 1`), whereas browser JavaScript (`window.getSelection()`, `String.prototype.slice`) indexes **UTF-16 code units** (`"𝑄".length == 2` via surrogate pairs for astral characters `> U+FFFF`). Storing Python code-point spans directly and indexing raw JS `.slice()` corrupts concept highlights and citation anchors wherever mathematical symbols (`𝑄`, `𝐾`, `𝐱`, `𝜃`, `∇𝓛`), rare CJK Extension B glyphs (`𠀀`), or emoji sequences (`👩‍🔬`) precede a span.

We tested `22` canonicalized strings (`NFC` + typographic ligature expansion `ﬁ`->`fi`, `ﬂ`->`fl`, `ﬀ`->`ff`, soft-hyphen strip `\u00ad`, line-wrap de-hyphenation) using `build_cp_to_utf16_table()` and `utf16_span_to_cp()`, executing actual JS `text.slice(utf16_start, utf16_end)` inside **Node.js `v24.13.0`**:

| Representative Case | Py CP Len | JS UTF-16 Len | Python Span `[start, end)` | JS UTF-16 Span `[start, end)` | UTF-16 Width Delta | JS `.slice()` Match |
|---|---:|---:|---|---|---:|---|
| `astral_math_attention` (`𝑄𝐾ᵀ / √dₖ`) | `56` | `60` | `[11, 20)` | `[11, 22)` | `+2` | Exact match |
| `multi_astral_preceding_span` (`𝐫 = 𝐟(𝐱) + 𝐱`) | `59` | `68` | `[31, 43)` | `[35, 51)` | `+4` | Exact match |
| `nfd_combining_accent_and_astral` (`Cafe\u0301` + `𝜃₀`) | `37` | `39` | `[0, 13)` | `[0, 14)` | `+1` | Exact match |
| `ligature_and_dehyphenation` (`Efﬁcient multi-\nhead`) | `53` | `54` | `[0, 29)` | `[0, 29)` | `0` | Exact match |
| `soft_hyphen_and_emoji_mix` (`Paper\u00adLens 🔬...`) | `53` | `58` | `[19, 36)` | `[20, 40)` | `+3` | Exact match |
| `zwj_emoji_sequence_boundary` (`👩‍🔬 ... 𝐞𝐪𝐮𝐚𝐭𝐢𝐨𝐧`) | `43` | `53` | `[20, 32)` | `[22, 42)` | `+8` | Exact match |
| `cjk_ext_b_supplementary` (`𠀀` preceding) | `50` | `51` | `[22, 41)` | `[23, 42)` | `0` (shifted `+1`) | Exact match |
| `trailing_astral_char` (`𝕏`) | `12` | `13` | `[11, 12)` | `[11, 13)` | `+1` | Exact match |
| `empty_zero_width_span` | `3` | `6` | `[1, 1)` | `[2, 2)` | `0` | Exact match |
| `full_block_span` (`ℋ(𝑋)...`) | `24` | `29` | `[0, 24)` | `[0, 29)` | `+5` | Exact match |

### 2.2 Aggregate Result
- **Node Version:** `v24.13.0`
- **JS `.slice()` & UTF-16 Length Exact Matches:** **`22 / 22` (`0` mismatches)**
- **Python Code-Point Round-Trip Accuracy:** **`22 / 22` (`0` drift)**
- **Invalid Mid-Surrogate Split Guard:** `utf16_span_to_cp("𝐴𝐵", 1, 3, strict=True)` cleanly raised `ValueError` (`mid_surrogate_rejected=True`).

---

## 3. POC-04B: PostgreSQL RLS & SQLAlchemy Pool Isolation Results

### 3.1 Environment & Role Hardening (`evals/poc04/test_rls_pool.py`)
- **Database Engine:** `PostgreSQL 16.16` (Debian `16.16-1.pgdg13+1`) inside isolated `pgvector/pgvector:pg16` container.
- **SQLAlchemy / Driver:** `sqlalchemy==2.1.10` (`MIT`) + `psycopg[binary]==3.3.10` (`LGPL-3.0-only`).
- **Runtime Role Privileges Verified:** `app_runtime` verified with `rolsuper=false`, `rolbypassrls=false`, `rolinherit=false`.
- **Policy Pattern Tested (`ENABLE` + `FORCE ROW LEVEL SECURITY`):**
  ```sql
  USING (owner_id = NULLIF(current_setting('app.owner_id', true), '')::uuid)
  WITH CHECK (owner_id = NULLIF(current_setting('app.owner_id', true), '')::uuid)
  ```

### 3.2 Critical Engineering Discovery: Transactional `RESET` Trap in `checkin` Hooks
During testing, `POC-04B` caught a real SQLAlchemy + PostgreSQL GUC pool pitfall:
1. If any code accidentally invokes session-level `set_config('app.owner_id', :oid, false)` (`is_local = false`), SQLAlchemy's default `pool_reset_on_return='rollback'` **does not reset** the committed session variable on return (`session_level_set_leak_without_checkin_hook = 1` row leaked to the next pooled checkout!).
2. **Even subtler trap caught live:** Running `cur.execute("RESET app.owner_id;")` inside a `checkin` hook *before* `dbapi_conn.rollback()` caused `rollback()` to **undo `RESET app.owner_id;`** inside PostgreSQL (because `SET`/`RESET` is transactional when autocommit is `False`), leaving `OWNER_A` still active on the recycled socket!
3. **Verified Fix (`ADR-018`):**
   - Always use **`set_config('app.owner_id', :oid, true)`** (`SET LOCAL` transaction-scoped) after beginning every tenant transaction; AND
   - In the SQLAlchemy engine `checkin` defense-in-depth listener, execute **`dbapi_conn.rollback()` FIRST, then `RESET app.owner_id;`, then `dbapi_conn.commit()`**.

### 3.3 Full Security & Concurrency Matrix

| Security / Isolation Probe | Outcome | Measured Evidence |
|---|---|---|
| `OWNER_A` scoped `SELECT` | **PASS** | `owner_a_visible_count = 1`, `owner_a_only_own = true` |
| Unset `app.owner_id` on recycled pooled connection (`SET LOCAL`) | **PASS** | `pooled_reuse_guc_cleared = true`, `pooled_reuse_unset_rows = 0` (`NULLIF('', '')` fail-closed!) |
| Hardened `checkin` hook (`rollback -> RESET -> commit`) after accidental session `SET` | **PASS** | `hardened_checkin_blocks_even_accidental_session_set = true` (`0` rows visible on next checkout) |
| Cross-owner guessed UUID `SELECT` under `OWNER_B` | **PASS** | `0` rows (`owner_b_guessed_select_count = 0`) |
| Cross-owner `UPDATE` & `DELETE` under `OWNER_B` | **PASS** | `rowcount = 0` for both `UPDATE` and `DELETE` |
| Cross-owner `INSERT` spoofing `owner_id = OWNER_A` | **PASS** | Rejected with `psycopg.errors.InsufficientPrivilege` (RLS `WITH CHECK`) |
| Cross-owner composite FK linkage (`OWNER_B` version -> `OWNER_A` paper) | **PASS** | Rejected with `psycopg.errors.ForeignKeyViolation` on `(owner_id, paper_id)` |
| **100 Concurrent Interleaved Transactions (`8` threads, `pool_size=2`)** | **PASS** | **`100 / 100` isolated (`0` leaks)** in `127.97 ms` |

---

## 4. Production Design Standards Confirmed (`ADR-018`)

1. Backend stores half-open Unicode code-point `[start_offset, end_offset)` into canonical `NFC` `normalized_text`; frontend uses matching `cp <-> utf16` conversion tables (`test_utf16_offsets.py` algorithm) before browser range/highlight rendering and rejects split surrogate pairs cleanly.
2. Backend DB layer uses `app_runtime` (`NOBYPASSRLS NOINHERIT`), `FORCE ROW LEVEL SECURITY` with `NULLIF(current_setting('app.owner_id', true), '')::uuid`, strict `set_config(..., true)` per transaction, AND `checkin` hook ordering `rollback() -> RESET app.owner_id -> commit()` plus composite `(owner_id, ...)` FKs.

---

## 5. Evidence Artifacts

- Scripts & Containers: [`evals/poc04/test_utf16_offsets.py`](../../evals/poc04/test_utf16_offsets.py), [`evals/poc04/Dockerfile.rls`](../../evals/poc04/Dockerfile.rls), [`evals/poc04/test_rls_pool.py`](../../evals/poc04/test_rls_pool.py), [`evals/poc04/run_poc04.ps1`](../../evals/poc04/run_poc04.ps1)
- Gitignored Outputs: `.eval_cache/poc04/utf16_results.json`, `.eval_cache/poc04/rls_results.json`
