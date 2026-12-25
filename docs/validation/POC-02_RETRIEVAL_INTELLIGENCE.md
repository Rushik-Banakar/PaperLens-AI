# POC-02: Retrieval Intelligence Benchmark & Configuration Report

**Task:** `T-01-02` (`POC-02`) | **Date:** 16 December 2026 | **Status:** **POC-02 PASSED**  
**Authoritative References:** [`docs/IMPLEMENTATION_ROADMAP.md`](../IMPLEMENTATION_ROADMAP.md), [`docs/TECHNICAL_DESIGN.md`](../TECHNICAL_DESIGN.md) (Sec 6 & Sec 8), [`docs/DATABASE_DESIGN.md`](../DATABASE_DESIGN.md) (Sec 5 & Sec 14), [`docs/AI_EVALUATION_STRATEGY.md`](../AI_EVALUATION_STRATEGY.md), [`docs/DECISION_LOG.md`](../DECISION_LOG.md) (`ADR-003`, `ADR-015`, `ADR-016`)

---

## 1. Executive Summary & Decision Status

`POC-02` validated PaperLens AI's offline CPU embedding, sparse full-text search, hybrid Reciprocal Rank Fusion (`RRF`), local ONNX cross-encoder reranking, multi-tenant/generation isolation, and `PostgreSQL 16 + pgvector` filtered scan scaling against real `Docling`-extracted chunks (`1706.03762`, `2005.11401`) plus targeted ML acronym stress fixtures inside isolated Docker containers.

**Overall Verdict:** **POC-02 PASSED**  
Every acceptance criterion (`D=384` `BAAI/bge-small-en-v1.5`, `< 5 ms` exact filtered vector scan, `'simple'` vs `'english'` `tsvector` quantification, MiniLM rerank quality gain & CPU fallback, `0` AGPL/proprietary packages, `0` cross-owner/inactive-generation leaks, and `pgvector >= 0.8.0` `HNSW` `iterative_scan` verification) passed with real measured outputs.

---

## 2. Environment, Containers & Package License Audit

| Component | Measured Value / Version | Notes |
|---|---|---|
| **Runtime Containers** | `poc02-retrieval:latest` (`python:3.11-slim`, `--memory=2g --cpus=2`, `HF_HUB_OFFLINE=1`) + `pgvector/pgvector:pg16` (`--memory=1g --cpus=1`) | Isolated Docker bridge network `poc02_net`; ephemeral containers destroyed post-run |
| **PostgreSQL & pgvector** | `PostgreSQL 16.16` (Debian 16.16) + `pgvector 1.0.0` | Exceeds `>= 0.8.0` `iterative_scan` prerequisite (`ADR-003`) |
| **Dense Embedding Model** | `BAAI/bge-small-en-v1.5` (`fastembed==0.10.0`, ONNX CPU) | `dimension = 384`, `max_length = 512`, L2 norms `[1.0, 1.0]` |
| **Cross-Encoder Reranker** | `Xenova/ms-marco-MiniLM-L-6-v2` (`fastembed==0.10.0`, ONNX CPU) | Lightweight L6 MiniLM reranker (`Apache-2.0`) |
| **Combined Offline Cache Footprint** | `453.22 MiB` (`/opt/fastembed_cache`) | Pre-baked inside image; runs zero-network (`HF_HUB_OFFLINE=1`) |
| **Container Peak Process Memory** | `495.13 MiB` (`VmHWM` / `ru_maxrss`) | Fits safely inside V1 slim `1–1.5 GiB` `api` / `worker` containers |

### License Compliance Audit (`35 / 35` Container Packages)
All `35` installed Python distributions inside `poc02-retrieval:latest` were inspected via `importlib.metadata`:
- `fastembed==0.10.0` (`Apache-2.0`), `onnxruntime==1.32.0` (`MIT License`), `tokenizers==0.23.3` (`Apache Software License`), `huggingface-hub==2.7.0` (`Apache-2.0`), `pgvector==0.5.1` (`MIT`), `numpy==2.4.6` (`BSD-3-Clause`), `psycopg==3.3.10` & `psycopg-binary==3.3.10` (`LGPL-3.0-only`).
- **Flagged GPL/AGPLv3/NVIDIA-Proprietary Packages:** **`0`** (Note: `asyncpg` [`Apache-2.0`] remains an optional clean alternative if pure permissive asyncio drivers are preferred in `backend/`).

---

## 3. Evaluation Corpus & Tokenizer-Exact Chunking

Real PDFs cached from `POC-01` were parsed offline via `poc01-docling:latest` (`--network=none`, `do_ocr=False`, `do_table_structure=True`, `evals/poc02/extract_papers.py`) and chunked with `BAAI/bge-small-en-v1.5`'s exact WordPiece `tokenizer.json` (`evals/poc02/chunker.py`, target `<= 440` content tokens, `60`-token intra-section overlap, tables atomic where `<= 490` tokens):

| Source Document | Extracted Blocks | Chunks Built | Max Chunk Tokens | Scope Role |
|---|---|---|---|---|
| `1706.03762.pdf` (*Attention Is All You Need*, 15p) | `154` | `48` | `443` | Real single-paper & multi-paper prose/tables |
| `2005.11401.pdf` (*RAG for Knowledge-Intensive NLP*, 19p) | `187` | `76` | `437` | Real single-paper & multi-paper prose/tables |
| `synth_ml_glossary` (*Acronym Stress Fixture*, 2p eq.) | `4` | `2` | `88` | Explicit `RoPE`, `GPT-4`, `KV-cache`, `INT4`, `L2`, `d_k` tests |
| **Total Indexed Owner A Corpus** | **`345`** | **`126`** | **`443` (`<= 512`)** | Seeded alongside inactive `building` decoy & Owner B tenant |

- **Gold Query Set (`evals/poc02/gold_queries_poc02.json`):** `24` human-verified queries mapped to exact inspected `chunk_id`s (`12` on `1706.03762`, `10` on `2005.11401`, `2` on `synth_ml_glossary`), plus `14` targeted FTS stress terms (`8` ML acronyms/identifiers, `6` morphological inflections).

---

## 4. Measured Embedding, SQL, and Scale Results

### 4.1 Local CPU Embedding Performance (`BAAI/bge-small-en-v1.5`)
- **Model Load Time:** `371.74 ms` (BGE-small), `513.22 ms` (MiniLM-L-6-v2)
- **Batch Indexing Throughput (`126` chunks, `batch_size=32`):** `17,634.4 ms` total (**`7.15 chunks/sec`**, **`139.96 ms/chunk`** — a 50-page paper of ~120 chunks embeds in ~17s on 2 CPU vCPUs)
- **Single Query Embedding Latency (24 queries):** **`15.27 ms` (`p50`)**, **`21.00 ms` (`p95`)**

### 4.2 Exact Filtered Vector Scan vs. `pgvector 1.0.0` `HNSW` + `iterative_scan`
Tested on real tables (`48` / `126` chunks) and a **5,000-row simulated multi-tenant table** (`target_paper` = `60` rows = `1.2%` selectivity; `OWNER_A` library = `250` rows = `5.0%` selectivity):

| Query Mode & Dataset | Planner / Index Config | Returned of `LIMIT 20` | Median Latency |
|---|---|---|---|
| **Single Paper Exact Filtered (`48` chunks)** | B-tree filter + cosine `<=>` seq scan | Exact | **`0.284 ms`** |
| **Multi-Paper Library Exact (`126` chunks)** | B-tree filter + cosine `<=>` seq scan | Exact | **`0.266 ms`** |
| **Scale Probe: Exact Filtered (`5,000` rows, `60` paper)** | B-tree/Seq filter + `<=>` | `20 / 20` | **`0.443 ms`** |
| **Scale Probe: Exact Filtered (`5,000` rows, `250` owner)** | Seq filter + `<=>` | `20 / 20` | **`0.582 ms`** |
| **`HNSW (m=16, ef_construction=64)` + `iterative_scan = off`** *(seqscan off)* | Post-filter graph walk (`1.2%` sel.) | **`1 / 20` (95% recall loss!)** | `0.654 ms` |
| **`HNSW` + `iterative_scan = strict_order`** *(seqscan off)* | `pgvector >= 0.8.0` iterative scan | **`20 / 20` (`100%` filled)** | **`5.675 ms`** |

**Scale Finding:** Under `5,000` total embeddings (`60–250` per filtered scope), exact filtered cosine scans finish in **`0.44–0.58 ms`** (`8x–11x` faster than the `< 5 ms` target) with exact recall and zero `HNSW` build cost (`1.84 s`). Crucially, forcing `HNSW` with default `hnsw.iterative_scan = off` at `1.2%` selectivity dropped `20` requested candidates down to **`1` result**—empirically confirming `ADR-003` that V1 should use **exact filtered scans only** (no `HNSW` in migration `0004`) and V2+ `HNSW` rollouts **must** enforce `SET LOCAL hnsw.iterative_scan = strict_order;`.

---

## 5. Full-Text Tokenizer & Hybrid + Reranker Benchmark Results

### 5.1 Stress Test: ML Acronyms vs. Morphological Inflections (`14` terms)
- **Exact ML Acronyms/Code Tokens (`RoPE`, `GPT-4`, `KV-cache`, `L2`, `warmup_steps`, `dk`, `RAG-Sequence`, `FAISS`):** `'simple'` = `8/8` (`100%`), `'english'` = `8/8` (`100%`), `dual` = `8/8` (`100%`). PostgreSQL's `'english'` parser preserves unknown uppercase/hyphenated ML tokens cleanly.
- **Inflected Words (`marginalizing`, `regularizing`, `concatenating`, `compressing`, `rotations`, `marginalizes`):** `'simple'` = **`1/6` (`16.7%`)**, whereas `'english'` = **`6/6` (`100%`)** and `dual` = **`6/6` (`100%`)**.

### 5.2 Multi-Paper Library Retrieval (`N = 24` Queries over `126` Chunks) & Single-Paper Scope

| Pipeline | Single-Paper `Hit@5` / `MRR@5` | Multi-Paper `Hit@1` | Multi-Paper `Hit@5` | Multi-Paper `MacroRecall@5` | Multi-Paper `MRR@5` | `MRR@10` |
|---|---:|---:|---:|---:|---:|---:|
| `dense_only` (`bge-small-en-v1.5`) | `1.000` / `0.9583` | `0.9167` | `1.0000` | `0.9792` | `0.9583` | `0.9583` |
| `fts_simple_or` *(naive un-filtered OR)* | `0.7083` / `0.5868` | `0.4583` | `0.6250` | `0.5417` | `0.5347` | `0.5458` |
| **`fts_english_or`** *(stopword-safe OR)* | **`1.000` / `0.8208`** | **`0.7500`** | **`1.0000`** | **`0.9583`** | **`0.8312`** | **`0.8312`** |
| `fts_dual_or` *(un-stripped `simple` + `english`)* | `0.8333` / `0.6639` | `0.5833` | `0.7500` | `0.6458` | `0.6368` | `0.6530` |
| `fts_dual_websearch_strict` *(implicit AND)* | `0.375` / `0.3472` | `0.3333` | `0.3750` | `0.3333` | `0.3472` | `0.3472` |
| `hybrid_rrf_k60` *(dense + `fts_dual_or`)* | `0.9583` / `0.8438` | `0.7083` | `1.0000` | `0.9167` | `0.8312` | `0.8312` |
| **`hybrid_rrf_plus_minilm_rerank` (`top-16`)** | **`1.000` / `1.0000`** | **`1.0000`** | **`1.0000`** | **`1.0000`** | **`1.0000`** | **`1.0000`** |

- **Cross-Encoder Impact:** `ΔMRR@5` = **`+0.1688`** on Multi-Paper (`0.8312 -> 1.0000`) and **`+0.1562`** on Single-Paper (`0.8438 -> 1.0000`).
- **Critical FTS Bug Discovered & Diagnosed:** Because `'simple'` does **not** strip English stopwords (`how`, `the`, `are`, `in`), naively OR-joining natural-language questions against `to_tsvector('simple', ...)` matched stopwords inside long tables/references (`0.6250` Hit@5) and dragged down `fts_dual_or` (`0.7500`). Meanwhile `'english'` strips stopwords automatically (`1.0000` Hit@5), and strict `websearch_to_tsquery` (`AND`) fails natural questions (`0.3750` Hit@5). **Production rule:** use **`'english'` `tsvector` + OR-disjunction** as primary sparse search, and feed **`'simple'` ONLY explicit non-stopword alphanumeric/code/acronym tokens** (e.g., `RoPE`, `KV-cache`, `L2`, `warmup_steps`, stripped of English stopwords before building `to_tsquery('simple', ...)`).

### 5.3 Per-Stage Latency Breakdown (`24` Multi-Paper Queries on 2 CPU vCPUs)

| Stage | `p50` (ms) | `p95` (ms) | Mean (ms) | Production Guidance |
|---|---:|---:|---:|---|
| Query embedding (`BAAI/bge-small-en-v1.5`) | `15.27` | `21.00` | `14.97` | Always run (`< 25 ms`) |
| Dense SQL (`exact <=>`) | `1.09` | `1.99` | `1.18` | Sub-2 ms (`V1`) |
| Sparse SQL (`GIN` `ts_rank_cd`) | `20.75` | `27.97` | `19.52` | Sub-30 ms |
| **Fast Hybrid RRF Total (no rerank)** | **~`37 ms`** | **~`51 ms`** | **~`36 ms`** | **Use directly for `M04` hover / budget-fallback** |
| MiniLM Cross-Encoder (`top-16` × ~400-tok) | `1,531.08` | `1,776.53` | `1,535.61` | Run for **`M05` RAG chat** (`top-12`–`16`, `2.5s` deadline bypass) |
| **End-to-End Hybrid + MiniLM Rerank** | **`1,572.79`** | **`1,808.02`** | **`1,574.36`** | Comfortable inside `M05` `60s` turn SLA |

---

## 6. Isolation, Generation Swapping & Reranker Fallback Checks

During development of `POC-02`, an initial run without an `index_generation_id` filter on `chunks` leaked the decoy `'poison::building'` chunk through the FTS branch into `RRF` (`KeyError: 'poison::building'`) — proving empirically that **both** dense `embeddings` and sparse `chunks` queries **must** filter by active `paper_versions.is_active = TRUE` / active `index_generations.is_active = TRUE` (`index_generation_id`). After adding the generation join on `chunks`:
- **Cross-Owner Leakage (`Owner B` vs `Owner A`):** **`0`** rows leaked (`owner_b_cross_leaks = 0`).
- **Inactive Generation Exclusion:** `'poison::building'` and `'owner_b::secret'` excluded from all active Owner A dense/FTS results (`false`).
- **Atomic Generation Swap (`COMMIT`/`ROLLBACK`):** Verified atomic flip of `is_active` within a single transaction.
- **Reranker Budget Bypass Fallback:** Tight deadline overrun (`0.001 ms` probe) bypassed cross-encoder and returned non-empty `Hybrid RRF` top-5 safely.

---

## 7. Finalized Retrieval Configuration (`ADR-016` Candidate)

1. **Embedding Model:** `BAAI/bge-small-en-v1.5` (`fastembed==0.10.0`, `D = 384`, `max_tokens = 512`, pre-baked cache, CPU ONNX).
2. **Vector Storage & Indexing (`V1`):** `PostgreSQL 16 + pgvector >= 0.8.0` exact filtered `<=>` cosine scan over B-tree `(owner_id, index_generation_id, paper_version_id)` (**no V1 HNSW**). Enable `HNSW` + `SET LOCAL hnsw.iterative_scan = strict_order;` only in V2/post-`25k` vectors.
3. **Full-Text Search:** Dual weighted `tsvector` (`GIN`) using `'english'` for natural-language OR terms + **stopword-filtered `'simple'`** weight `'A'` boost strictly for uppercase/hyphenated/code/acronym tokens (`[A-Za-z0-9_-]+` minus English stopwords); avoid strict `websearch_to_tsquery` `AND` on multi-sentence questions. Also enforce active `index_generation_id` / `paper_versions.is_active = TRUE` on FTS `chunks` queries!
4. **Reranking Policy:** `Xenova/ms-marco-MiniLM-L-6-v2` (`Apache-2.0`) reranking top `12–16` -> `5–8` for **`M05` RAG chat** with a **`2.5s` CPU budget bypass** back to `RRF` (`k=60`). Keep **`M04` hover retrieval** on `RRF` (`~37 ms`) unless small top-6 context is explicitly needed.

---

## 8. Reproduction & Evidence Artifacts

- Scripts & Fixtures: [extract_papers.py](../../evals/poc02/extract_papers.py), [chunker.py](../../evals/poc02/chunker.py), [Dockerfile.retrieval](../../evals/poc02/Dockerfile.retrieval), [prepare_corpus.ps1](../../evals/poc02/prepare_corpus.ps1), [gold_queries_poc02.json](../../evals/poc02/gold_queries_poc02.json), [benchmark_retrieval.py](../../evals/poc02/benchmark_retrieval.py), [run_poc02.ps1](../../evals/poc02/run_poc02.ps1)
- Local Gitignored Run Output: `.eval_cache/poc02/extracted_papers.json`, `.eval_cache/poc02/chunks_corpus.json`, `.eval_cache/poc02/poc02_results.json`
