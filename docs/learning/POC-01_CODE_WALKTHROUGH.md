# POC-01 Code Walkthrough & Engineering Interview Guide

**Scope:** Actual implemented code, test containers, diagnostics, and measured outputs of **`T-01-01` (`POC-01`: Isolated Parser & Crop Sandbox Benchmark)** for PaperLens AI.  
**Authoritative References:** [benchmark_runner.py](../../evals/poc01/benchmark_runner.py), [POC-01_DOCUMENT_INTELLIGENCE.md](../../docs/validation/POC-01_DOCUMENT_INTELLIGENCE.md), [DECISION_LOG.md](../../docs/DECISION_LOG.md#L47-L51).

---

## 1. Simple Feature Overview

### What `POC-01` Does in Plain English
Before PaperLens AI can highlight technical terms on a research paper (`M04`) or answer citation-grounded questions (`M05`), it must turn an untrusted uploaded PDF file into **clean text in human reading order**, **headings**, **structured tables**, and **cropped figure/equation PNG images**—while protecting the server from hostile PDF exploits, avoiding AGPLv3 license contamination, and staying within our `0`-paid-API, CPU-only `16 GiB` development laptop constraints.

`POC-01` is an **isolated experimental harness** (separate from future production `backend/` and `apps/web/` code) that:
1. Builds controlled synthetic PDFs (testing two columns, rotated pages, corrupted `ToUnicode` font maps, image-only scans, prompt-injection strings, truncated files, and 50-page stress documents) and downloads 2 public arXiv papers (`1706.03762` *Attention Is All You Need*, `2005.11401` *RAG*) into a gitignored cache.
2. Packages candidate Python PDF libraries into **two network-disabled (`--network=none`), read-only (`--read-only`) Linux containers**: a lightweight image (`poc01-light`) and a deep-learning document-layout image (`poc01-docling`).
3. Runs 6 parser variants across all 12 documents, tests 150/200 DPI bounding-box figure/table cropping, verifies sandbox security invariants, and probes tight Docker memory caps (`256m`–`1536m`) to discover real OOM limits (`exit 137`).

### What Was Actually Built vs. Future Production Work
- **Implemented in POC-01:** Synthetic PDF fixture generator, arXiv hash-verified fetcher, two isolated Docker images, unified extraction + XY-cut + cropping + cgroup profiling runner (`benchmark_runner.py`), targeted root-cause diagnostics (`diag_inspect.py`), PowerShell orchestrator (`run_poc01_docker.ps1`), empirical validation report, and `ADR-015`.
- **NOT Yet Implemented (Deferred to Phase 02+):** Persistent FastAPI/Worker IPC queues (`T-03-02`, `T-03-03`), PostgreSQL/pgvector persistence (`0003_papers_ingestion`), section chunking (`T-03-04`), concept extraction (`FR-04-001`), UI reader (`M03`), and automated fallback retry orchestration in production workers.

---

## 2. File-by-File Inventory (Task 1)

| File Path | Classification | Purpose & Role in Execution Flow | Important Classes / Functions | Direct Dependencies |
| :--- | :--- | :--- | :--- | :--- |
| [benchmark_runner.py](../../evals/poc01/benchmark_runner.py) (`1,284` lines) | **Core Logic** | In-container entrypoint executing security probes, preflight gates, 6 parser configurations, `ToUnicode` checks, IoU/order scoring, 150/200 DPI cropping, and cgroup RAM/CPU timing. | `collect_env_and_security` (`L68`), `analyze_tounicode_quality` (`L170`), `preflight_pdf_bytes` (`L237`), `bbox_iou` (`L264`), `run_pypdfium2_raw` (`L283`), `run_pdfplumber_raw` (`L356`), `_detect_column_gutter` (`L437`), `_group_words_into_lines` (`L486`), `run_hybrid_pdfplumber_pypdfium2` (`L514`), `_get_docling_converter` (`L706`), `run_docling_candidate` (`L730`), `score_result` (`L856`), `pdf_bbox_to_rotated_pixels` (`L949`), `run_crop_benchmark` (`L1004`), `measure_call` (`L1103`), `main` (`L1136`). | `pypdfium2`, `pdfplumber`, `Pillow`, `docling` *(when `--suite docling`)*, Python stdlib (`unicodedata`, `resource`, `socket`, `statistics`). |
| [diag_inspect.py](../../evals/poc01/diag_inspect.py) (`156` lines) | **Core Diagnostic Logic** | Isolated diagnostic probe inspecting root causes of benchmark anomalies: Docling Markdown `\_` escaping vs raw block order, `pdfplumber` `x_tolerance=1.5` spacing fix, and XY-cut continuous-gap ablation. | `count_order_markers` (`L14`), `run_docling_diag` (`L30`), `run_light_diag` (`L47`), `_group_continuous_spans` (`L80`), `main` (`L142`). | Imports `benchmark_runner`, `pdfplumber`, `pypdfium2`. |
| [generate_fixtures.py](../../evals/poc01/generate_fixtures.py) (`639` lines) | **Supporting Infrastructure** *(Test Generator)* | Pure-Python raw PDF 1.4 byte-stream generator producing 10 adversarial/layout test PDFs and exact ground-truth coordinate JSONs with zero external PDF writer libs. | `MinimalPdfBuilder` (`L20`), `create_single_column_pdf` (`L252`), `create_two_column_pdf` (`L339`), `create_rotated_landscape_pdf` (`L419`), `create_defective_tounicode_pdf` (`L451`), `create_scanned_image_pdf` (`L478`), `create_prompt_injection_pdf` (`L490`), `create_n_page_stress_pdf` (`L507`), `create_heavy_near_25mb_50p_pdf` (`L546`), `main` (`L580`). | Python stdlib only (`zlib`, `hashlib`, `json`, `pathlib`). |
| [fetch_arxiv_eval.py](../../evals/poc01/fetch_arxiv_eval.py) (`80` lines) | **Supporting Infrastructure** *(Eval Data Fetcher)* | Politely (`3.5 s` delay) downloads `1706.03762` & `2005.11401` into gitignored `.eval_cache/poc01/papers/` and records SHA-256 checksums in `evals/manifest.json` (`ADR-011`). | `main` (`L34-L76`). | Python stdlib (`urllib.request`, `hashlib`, `json`, `time`). |
| [Dockerfile.light](../../evals/poc01/Dockerfile.light) (`20` lines) | **Supporting Infrastructure** *(Sandbox Runtime)* | Builds `67.78 MiB` `poc01-light:latest` image with pinned `pypdfium2==5.15.2` + `pdfplumber==0.11.11`, writable `/tmp` cache env, and non-root `appuser` (`UID 10001`). | Docker build steps (`L1-L20`). | Base image `python:3.11-slim`, PyPI wheels. |
| [Dockerfile.docling](../../evals/poc01/Dockerfile.docling) (`74` lines) | **Supporting Infrastructure** *(ML Sandbox Runtime)* | Builds `1,821.95 MiB` `poc01-docling:latest` image installing CPU-only PyTorch first, verifying zero `nvidia-*`/`cuda` packages, pre-fetching 7 model directories + warming up OCR during build, and locking runtime to offline mode (`HF_HUB_OFFLINE=1`). | Model download & warmup heredoc (`L31-L62`), CPU CUDA check (`L27`). | `python:3.11-slim`, `apt` GL/glib/OpenMP libs, PyTorch CPU index, `docling==2.159.0`. |
| [run_poc01_docker.ps1](../../evals/poc01/run_poc01_docker.ps1) (`177` lines) | **Supporting Infrastructure** *(Host Orchestrator)* | Windows PowerShell 5.1 runner that boots Docker Desktop, applies hardening flags (`--network=none`, `--read-only`, `--cap-drop=ALL`, `--pids-limit=256`, `--memory-swap == --memory`), executes cold/full/OOM suites, writes host timing metadata, and stops Docker Desktop in `finally`. | `Convert-PsObjectToHashtable` (`L18`), `Ensure-DockerRunning` (`L28`), `Invoke-IsolatedContainer` (`L49`), action branches (`build_light`, `build_docling`, `run_light`, `run_docling`, `limit_probes`). | Windows Docker Desktop CLI, Windows PowerShell 5.1. |
| [ground_truth_synth.json](../../evals/fixtures/ground_truth_synth.json) (`216` lines) + `evals/fixtures/*.pdf` | **Supporting Artifacts** | Expected headings, Unicode strings, `ORDER_01`–`15`, table row/col shapes, PDF coordinates (`bbox_pdf`), negative expectations, and file SHA-256 digests. | JSON fixtures written by `generate_fixtures.py`. | — |
| [manifest.json](../../evals/manifest.json) (`35` lines) | **Supporting Metadata** | Audit manifest indexing local `.eval_cache/` arXiv PDFs via SHA-256 without committing third-party binaries (`ADR-011`). | JSON written by `fetch_arxiv_eval.py`. | — |
| [.gitignore](../../.gitignore) (`19` lines) | **Supporting Config** | Blocks `.eval_cache/`, `.env`, Python bytecode, and logs from Git commits (`L14-L15`). | Git ignore rules. | — |
| [POC-01_DOCUMENT_INTELLIGENCE.md](../../docs/validation/POC-01_DOCUMENT_INTELLIGENCE.md) (`277` lines) | **Validation Output** | Empirical validation report covering environment, licenses, extraction quality, cropping, CPU/RAM/OOM limits, failure post-mortems, and `T-01-01` acceptance sign-off. | Sections 1–12. | Derived from `.eval_cache/poc01/results/*.json` & `crops/*.png`. |
| [DECISION_LOG.md](../../docs/DECISION_LOG.md#L47-L51) | **Architecture Record** | Added `ADR-015` locking the verified V1 parser stack (`Docling` primary `@ 3g`/`concurrency=1`, `pypdfium2` preflight/cropper, `pdfplumber` low-memory fallback). | `ADR-015` row (`L47-L51`). | `POC-01_DOCUMENT_INTELLIGENCE.md`. |

---

## 3. Complete Code Execution Flow (Task 2)

From raw fixture creation on the Windows host to verified JSON metrics and PNG crops inside `.eval_cache/poc01/results/`, execution follows four sequential stages:

```mermaid
flowchart TD
    A["Host Setup: generate_fixtures.py (L580) & fetch_arxiv_eval.py (L34)"] --> B["Docker Image Build: Dockerfile.light / Dockerfile.docling"]
    B --> C["Host Orchestrator: run_poc01_docker.ps1 -> Ensure-DockerRunning (L28) -> Invoke-IsolatedContainer (L49)"]
    C -->|"docker run --network=none --read-only --cap-drop=ALL"| D["Container Entry: benchmark_runner.py main() (L1136)"]
    D --> E["Security & License Audit: collect_env_and_security() (L68)"]
    D --> F["Per-Document Execution Loop wrapped in measure_call() (L1103, L1213)"]
    F --> G{"Preflight Gate: preflight_pdf_bytes() (L237)"}
    G -->|"Fail: magic / >25MiB / >50p / corrupt"| H["Early Return rejected_* (L288, L737)"]
    G -->|"Pass"| I["Candidate Parser: pypdfium2_raw / pdfplumber_raw / hybrid / docling_*"]
    I --> J["ToUnicode Quality Gate: analyze_tounicode_quality() (L170)"]
    J --> K["Ground-Truth & ArXiv Scoring: score_result() (L856)"]
    D --> L["Light Suite Only: run_crop_benchmark() (L1004) @ 150 & 200 DPI"]
    K --> M["Output Serialization: /output/*_full_results.json + /output/crops/*.png"]
    L --> M
```

### Detailed Step-by-Step Trace
1. **Fixture & Manifest Preparation (`Host`):**
   - Running [generate_fixtures.py](../../evals/poc01/generate_fixtures.py#L580-L635) constructs `MinimalPdfBuilder` PDF 1.4 byte streams (`add_obj`, `add_stream`, `add_standard_fonts`, `add_page`, `build`) writing 8 small PDFs + `ground_truth_synth.json` into `evals/fixtures/` and 50p/51p stress PDFs into `.eval_cache/poc01/fixtures/`.
   - Running [fetch_arxiv_eval.py](../../evals/poc01/fetch_arxiv_eval.py#L34-L76) downloads `1706.03762.pdf` and `2005.11401.pdf` (`3.5 s` delay between requests), verifies `%PDF-` magic headers (`L49`), computes SHA-256 digests (`L55`), and writes [manifest.json](../../evals/manifest.json).
2. **Host-to-Container Launch ([run_poc01_docker.ps1](../../evals/poc01/run_poc01_docker.ps1#L49-L89)):**
   - `Ensure-DockerRunning` (`L28-L47`) starts Docker Desktop and polls `docker info` (failing immediately if CLI start errors).
   - `Invoke-IsolatedContainer` (`L49-L89`) mounts input fixtures read-only (`:ro`) at `/input_synth`, `/input_cache/fixtures`, `/input_cache/papers`, mounts only the output directory writable (`:rw`) at `/output`, locks CPU threads (`OMP_NUM_THREADS=4`, `MKL_NUM_THREADS=4`, `TORCH_NUM_THREADS=4`), enforces `--network=none`, `--read-only`, `--cap-drop=ALL`, `--security-opt=no-new-privileges`, `--pids-limit=256`, `--memory=$Memory --memory-swap=$MemorySwap`, and measures total host container wall time with `[System.Diagnostics.Stopwatch]`.
   - The `finally` block (`L174-L177`) shuts Docker Desktop back down cleanly.
3. **In-Container Orchestration ([benchmark_runner.py](../../evals/poc01/benchmark_runner.py#L1136-L1281)):**
   - `main()` parses `--suite {light,docling}`, `--mode {full,cold_single,limit_probe}`, and `--warm-runs`, loads both ground-truth JSONs (`L1149-L1150`), and maps candidate lambdas (`L1169-L1180`).
   - In `cold_single` / `limit_probe` (`L1182-L1200`), a fresh container runs **one** candidate on **one** target wrapped in `measure_call()` (`L1103`) and writes `<suite>_<mode>_<candidate>_<target>.json`.
   - In `full` mode (`L1203-L1280`), it runs `collect_env_and_security()` (`L68`), executes every candidate across all 12 fixtures (skipping only `docling_default_with_ocr` on `large_50p_heavy.pdf` at `L1210`), runs `docling` raw malformed bypass probes (`L1226-L1230`), performs `n` repeated warm runs (`L1234-L1256`), executes `run_crop_benchmark()` (`L1259-L1266`) under `light`, verifies zero `/tmp/pwned` side effects (`L1268`), and writes `light_full_results.json` or `docling_full_results.json`.
4. **Preflight -> Parse -> `ToUnicode` -> Score -> Crop:**
   - Every candidate opens with `preflight_pdf_bytes(path)` (`L237-L261`) enforcing `MAX_BYTES_V1` (`25 MiB`), `%PDF-` magic header, PDFium openability, `>= 1` page, and `<= MAX_PAGES_V1` (`50` pages).
   - Valid documents run the parser (`run_pypdfium2_raw` `L283`, `run_pdfplumber_raw` `L356`, `run_hybrid_pdfplumber_pypdfium2` `L514`, or `run_docling_candidate` `L730`), followed by `analyze_tounicode_quality()` (`L170-L234`) to separate clean PDFs from image-only scans and garbled fonts.
   - `score_result()` (`L856-L943`) evaluates `NFC`-normalized text against ground truth and arXiv invariants, computes `bbox_iou` (`L264-L277`), and saves crop PNGs via `pdf_bbox_to_rotated_pixels()` (`L949-L1001`) inside `run_crop_benchmark()` (`L1004-L1097`).

---

## 4. Important Code Snippets with Exact References

### Snippet 1 — Pre-Parse Security & Bounds Gate (`benchmark_runner.py`, `L237-L261`)
Enforces V1 upload limits and catches corrupted headers **before** heavyweight `pdfplumber` or ML `Docling` pipelines touch untrusted bytes:
```python
def preflight_pdf_bytes(path: Path) -> tuple[bool, str, dict[str, Any]]:
    import pypdfium2 as pdfium

    size = path.stat().st_size
    if size > MAX_BYTES_V1:
        return False, "rejected_size_limit", {"bytes": size, "max_bytes": MAX_BYTES_V1}
    with path.open("rb") as f:
        magic = f.read(16)
    if not magic.startswith(b"%PDF-"):
        return False, "rejected_invalid_magic", {"bytes": size, "header_hex": magic[:8].hex()}

    try:
        doc = pdfium.PdfDocument(str(path))
    except Exception as exc:
        return False, "rejected_corrupt", {"bytes": size, "error": f"{type(exc).__name__}: {exc}"}

    try:
        n_pages = len(doc)
        if n_pages <= 0:
            return False, "rejected_corrupt", {"bytes": size, "error": "Zero pages"}
        if n_pages > MAX_PAGES_V1:
            return False, "rejected_page_limit", {"bytes": size, "page_count": n_pages, "max_pages": MAX_PAGES_V1}
        return True, "ok", {"bytes": size, "page_count": n_pages}
    finally:
        doc.close()
```

### Snippet 2 — Ratio-Based `ToUnicode` CMap Gate (`benchmark_runner.py`, `L188-L223`)
Catches Private Use Area (`Co`), control (`Cc`/`Cs`/`Cn`), replacement (`\ufffd`), and unresolved `(cid:N)` glyphs at both document and per-page levels without false-flagging long arXiv papers containing minor math glyph quirks:
```python
            cat = unicodedata.category(ch)
            if ch == "\ufffd":
                p_repl += 1
            elif cat == "Co":
                p_pua += 1
            elif cat in ("Cc", "Cs", "Cn"):
                p_ctrl += 1
            elif cat[0] in ("L", "N", "P", "S"):
                p_print += 1
# ...
    doc_ratio = (total_printable / total_non_ws) if total_non_ws > 0 else 0.0
    bad_ratio = ((total_pua + total_ctrl + total_repl) / total_non_ws) if total_non_ws > 0 else 0.0
    cid_ratio = (total_cid / total_non_ws) if total_non_ws > 0 else 0.0
    if total_non_ws < 10 and has_images:
        flag = "scanned_no_text"
    elif total_non_ws < 10:
        flag = "empty_no_text"
    elif doc_ratio < 0.85 or min_page_ratio < 0.70 or bad_ratio > 0.05 or cid_ratio > 0.05:
        flag = "partial_or_defective_tounicode"
    else:
        flag = "good"
```

### Snippet 3 — Two-Column XY-Cut Gutter Projection (`benchmark_runner.py`, `L437-L483`)
Projects word X-intervals onto 2-point horizontal bins in the central 38%–62% band to locate a vertical column gutter `>= 10 pt` wide:
```python
def _detect_column_gutter(words: list[dict[str, Any]], page_w: float) -> float | None:
    if len(words) < 16 or page_w <= 0:
        return None
    c_start = page_w * 0.38
    c_end = page_w * 0.62
    step = 2.0
    bins = int((c_end - c_start) / step)
    occ = [0] * bins
    for w in words:
        wx0, wx1 = float(w["x0"]), float(w["x1"])
        if (wx1 - wx0) > page_w * 0.55:
            continue
        b0 = max(0, int((wx0 - c_start) / step))
        b1 = min(bins - 1, int((wx1 - c_start) / step))
        if wx1 >= c_start and wx0 <= c_end:
            for bi in range(b0, b1 + 1):
                occ[bi] += 1
    # Find longest contiguous run with count <= 1 and check left_n >= 6 and right_n >= 6
```

### Snippet 4 — Docling Offline Pipeline & Structured Provenance (`benchmark_runner.py`, `L714-L727`, `L777-L806`)
Loads pre-fetched `/opt/models/docling` artifacts offline and converts Docling's top-left `BoundingBox` provenance back into PDF bottom-left `[l, b, r, t]` points:
```python
    opts = PdfPipelineOptions(
        artifacts_path="/opt/models/docling",
        do_ocr=do_ocr,
        do_table_structure=True,
    )
# ...
        for idx, (item, _lvl) in enumerate(doc.iterate_items(), start=1):
            # maps item.label -> heading/table/figure/equation/caption/paragraph
            provs = getattr(item, "prov", []) or []
            pno = int(provs[0].page_no) if provs else 1
            if provs and getattr(provs[0], "bbox", None) is not None:
                bb = provs[0].bbox
                ph = page_heights.get(pno, 792.0)
                bl = bb.to_bottom_left_origin(page_height=ph)
                b_pdf = [round(float(bl.l), 2), round(float(bl.b), 2), round(float(bl.r), 2), round(float(bl.t), 2)]
```

### Snippet 5 — Rotation-Aware PDF-to-Pixel Crop Transform (`benchmark_runner.py`, `L949-L1001`)
Validates numeric finiteness, clamps partial overhang, rejects completely out-of-bounds/inverted boxes, and maps unrotated PDF MediaBox coordinates onto PDFium's clockwise-rotated (`0/90/180/270`) raster bitmap:
```python
    nx0, nx1 = (x0 - mx0) / mw, (x1 - mx0) / mw
    ny0, ny1 = (y0 - my0) / mh, (y1 - my0) / mh
    rot = rotate_deg % 360

    if rot == 0:
        rx0, ry0, rx1, ry1 = nx0, 1.0 - ny1, nx1, 1.0 - ny0
    elif rot == 90:
        rx0, rx1 = ny0, ny1
        ry0, ry1 = nx0, nx1
    elif rot == 180:
        rx0, rx1 = 1.0 - nx1, 1.0 - nx0
        ry0, ry1 = ny0, ny1
    elif rot == 270:
        rx0, rx1 = 1.0 - ny1, 1.0 - ny0
        ry0, ry1 = 1.0 - nx1, 1.0 - nx0
```

### Snippet 6 — Hardened Container Launch (`run_poc01_docker.ps1`, `L58-L78`)
Enforces zero network egress, immutable rootfs, dropped Linux capabilities, swapless hard memory cap (so OOM triggers deterministic `137`), and strict `:ro` vs `:rw` separation:
```powershell
    $argsList = @(
        "run", "--rm",
        "--network=none",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--pids-limit=256",
        "--memory=$Memory",
        "--memory-swap=$MemorySwap",
        "--cpus=$Cpus",
        "-e", "OMP_NUM_THREADS=4", "-e", "MKL_NUM_THREADS=4", "-e", "TORCH_NUM_THREADS=4",
        "--tmpfs", "/tmp:rw,nosuid,nodev,size=512m",
        "-v", "${SynthDir}:/input_synth:ro",
        "-v", "${CacheFixtures}:/input_cache/fixtures:ro",
        "-v", "${CachePapers}:/input_cache/papers:ro",
        "-v", "${OutDir}:/output:rw",
        $Image
    ) + $RunnerArgs
```

---

## 5. Core Concepts Mapped to Actual Code (Task 3)

| Concept | Exact File & Function Location | Engineering vs. AI/ML Mechanics |
| :--- | :--- | :--- |
| **PDF Validation** | `benchmark_runner.py`: `preflight_pdf_bytes` (`L237-L261`) | **Deterministic Systems Engineering:** Verifies file size `<= 25 MiB`, raw 5-byte `%PDF-` magic header, C++ PDFium xref/catalog parsing, page count `> 0` and `<= 50`. |
| **PDF Text Extraction** | `benchmark_runner.py`: `run_pypdfium2_raw` (`L283-L350`), `run_pdfplumber_raw` (`L356-L431`) | **Deterministic Parsing:** PDFium walks the C++ page content stream returning bounding rects (`tp.get_text_bounded`, `tp.get_rect`); `pdfminer.six` inside `pdfplumber` groups glyphs using geometric tolerances (`x_tolerance`, `y_tolerance`). |
| **Docling Document Parsing** | `benchmark_runner.py`: `_get_docling_converter` (`L706`), `run_docling_candidate` (`L730`) | **ML + Deterministic Hybrid:** Uses C++/PDFium backends to read raw page vector primitives/bitmaps, then passes page images through **ML Layout Detection (`docling-layout-heron` / RT-DETR object detector)**, **TableFormer** (transformer table cell structure recovery), and optionally **CodeFormulaV2** / **DocumentFigureClassifier** / **RapidOCR**. |
| **Reading Order Reconstruction** | `benchmark_runner.py`: `_detect_column_gutter` (`L437`), `L608-L628`; `diag_inspect.py` `L80-L131`; Docling `iterate_items` (`L777`) | **Rule-Based Geometry vs. Learned Layout Reading Order:** `hybrid` builds a 1D X-occupancy histogram over centered words (`0.38..0.62 * pw`), separates spanning headers, and walks Top -> Left Column -> Right Column. Docling orders detected layout regions (`Title`, `SectionHeader`, `Text`, `Picture`, `Table`) hierarchically across columns without brittle XY thresholds. |
| **Section & Paragraph Extraction** | `benchmark_runner.py`: `flush_para` (`L633-L676`), Docling labels (`L779-L790`) | **Deterministic Heuristics vs. Semantic Classification:** `hybrid` de-hyphenates soft line breaks (`word-\nnext -> wordnext` when `[-2].isalpha()` and `nxt[0].islower()`) and infers headings when `size >= 1.12 * median_size` or bold without trailing period. Docling classifies `section_header` / `title` blocks via visual + textual features. |
| **Table & Figure Extraction** | `benchmark_runner.py`: `find_tables` & rect clustering (`L556-L601`), Docling `doc.tables` / `PictureItem` (`L783-L830`) | **Vector Rule Mining vs. Transformer Table Structure:** `pdfplumber.find_tables()` detects vector intersections (`L556`), and `hybrid` merges overlapping images/rects `>= 60x35 pt` (`L580-L598`). Docling's **TableFormer** model predicts logical row/column grid spans (`data.grid`, `num_rows`, `num_cols`) even on borderless tables. |
| **Bounding Box Calculation** | `benchmark_runner.py`: `L394`, `L562`, `L659`, `L800` | **Coordinate Space Algebra:** PDF stores Y ascending from **bottom-left** (`[x0, y0, x1, y1]`); `pdfplumber` and Docling (`CoordOrigin.TOPLEFT`) count Y descending from **top-left**. `ph - bottom` (`pdfplumber`) and `bb.to_bottom_left_origin(page_height=ph)` (Docling) normalize both back to PDF points. Note: rotated pages must distinguish **display** vs **unrotated MediaBox** origins! |
| **Figure & Equation Cropping** | `benchmark_runner.py`: `pdf_bbox_to_rotated_pixels` (`L949`), `run_crop_benchmark` (`L1004`) | **Zero-VLM Deterministic Rasterization:** Renders the target PDF page directly via `pypdfium2` at `scale = dpi / 72.0` (`150` and `200` DPI), applies clockwise 2D rotation matrix permutation for `Rotate in {0, 90, 180, 270}`, crops with Pillow (`cropped.save(..., "PNG")`), and checks ink density via grayscale histogram (`sum(hist[:245])`). |
| **`ToUnicode` Validation** | `benchmark_runner.py`: `analyze_tounicode_quality` (`L170-L234`) | **Unicode / PDF Encoding Forensics:** PDF files do **not** store plain UTF-8 text; they draw glyphs from font subsets and translate glyph codes back to Unicode via optional `/ToUnicode` CMaps. Broken or obfuscated CMaps output Private Use Area (`Co`), control (`Cc`), replacement (`\ufffd`), or `(cid:N)` strings. Computing per-page and document printable ratios detects broken fonts (`0.2342` / `0.0`) before downstream RAG ingestion or OCR routing. |
| **Ground-Truth Comparison** | `benchmark_runner.py`: `score_result` (`L856-L943`); `diag_inspect.py`: `count_order_markers` (`L14-L27`) | **Deterministic Evaluation Metrics:** Normalizes Unicode with `NFC` (`café` composed == decomposed), counts marker substring recall, computes **exact pairwise inversion count** ($O(k^2)$ over `ORDER_01..15`, $105$ pairs, analogous to Kendall's $\tau$ rank correlation), and validates arXiv section choreography. |
| **IoU Calculation** | `benchmark_runner.py`: `bbox_iou` (`L264-L277`) | **Standard Object-Detection Geometry:** Computes $\text{IoU} = \frac{\text{Area}(A \cap B)}{\text{Area}(A \cup B)}$ between predicted block/table/figure boxes and annotated ground-truth boxes. |
| **CPU & Memory Benchmarking** | `benchmark_runner.py`: `read_proc_status_kb` (`L25`), `read_cgroup_stats` (`L39`), `measure_call` (`L1103`) | **Linux Kernel Telemetry:** Reads `/sys/fs/cgroup/memory.peak` (kernel-enforced peak container RSS + page cache), `/proc/self/status` `VmHWM` (process physical high-water mark), `resource.getrusage`, and `cpu.stat` `usage_usec` (`(cpu_ms / wall_ms) * 100%` reveals multi-core thread saturation > 100%). |
| **Parser Fallback Experiments** | `run_poc01_docker.ps1`: `limit_probes` (`L156-L163`); `diag_inspect.py` (`L47-L139`) | **Resilience Engineering:** Sweeps hard swapless `--memory` limits (`256m`, `512m`, `1g`, `1536m`) verifying lightweight `pypdfium2 + pdfplumber` survival at `256m` (`160.9 MiB` peak) where Docling hits Linux OOM kill (`exit 137`), plus ablations proving `x_tolerance=1.5` restores lost spaces on LaTeX captions. |
| **Docker Security & Isolation** | `collect_env_and_security` (`L68-L167`), `Dockerfile.light`, `Dockerfile.docling`, `run_poc01_docker.ps1` (`L58-L77`) | **Defense in Depth (`ADR-008`):** Separates build-time package/weight fetching from runtime (`--network=none`), drops all kernel capabilities (`--cap-drop=ALL`), runs as `UID 10001`, freezes rootfs (`--read-only`), prevents privilege escalation (`no-new-privileges`), caps PIDs (`256` against fork bombs), and probes TCP/DNS/FS failures directly at runtime. |

---

## 6. Technology Decisions & Empirical Evidence (Task 4)

| Choice | Supporting POC-01 Evidence | Advantages | Disadvantages | Engineering Trade-Off |
| :--- | :--- | :--- | :--- | :--- |
| **1. `Docling` (`2.159.0` default `docling-parse`) as Primary Parser** | `15/15` (`0` inv) 2-col order; `9/9` (`1706.03762`) & `8/8` (`2005.11401`) arXiv markers; `27`/`35` headings; `5`/`7` accurate tables (`0.975+` IoU); cleanly caught malformed streams. | Handles complex multi-column academic layouts, borderless tables (TableFormer), and captions far better than brittle pixel heuristics; active MIT ecosystem. | Heavy (`1.82 GiB` image); `82–178 s` cold start; `1.75–6.15 s/p` CPU latency; OOM-kills (`exit 137`) at `<= 1.5 GiB` RAM. | Worth the RAM/latency budget **only** for asynchronous background workers with `>= 3.0 GiB` RAM cap and `concurrency = 1`. |
| **2. `pypdfium2` (`5.15.2`) for Preflight & Cropping** | `< 115 ms` corrupt/magic/51p rejection; `12.5 ms/p` on 50p raw text; **`22/22` crops passed** (`64–460 ms`) across 150/200 DPI + `Rotate=90`; `< 180 MiB` RAM; `BSD-3-Clause/Apache-2.0`. | Fast C++ PDFium engine; zero PyTorch deps; handles high-DPI rendering, page rotations, magic bytes, and `ToUnicode` pre-checks effortlessly. | Zero semantic layout classification (`heading_count = 0`), zero table grid structure extraction. | Ideal **front-door bouncer and image rasterizer** paired with Docling's structural layout intelligence. |
| **3. `pdfplumber` (`0.11.11`) as Fallback** | Survived `--memory=256m` (`160.91 MiB` peak) on 50p `14.91 MiB` PDF (`4.1–6.2 s`); `67.78 MiB` combined light image; MIT license. | Very low RAM floor (`< 205 MiB`), trivial pure-Python inspection, reliable bordered tables. | Default `x_tolerance=3.0` merges LaTeX captions (`"Figure1:"` — fixed via `x_tolerance=1.5`); slow (`27 s`) on dense TikZ vector graphics (`1706.03762`); heuristic 2-col splitter still fragile (`6` inv). | Keep strictly as a **`< 512 MiB` / OOM `137` fallback** rather than primary academic layout engine. |
| **4. `Pillow` (`13.0.0`) for Cropping & Ink QA** | Cropped `pil_img.crop(px_box)` & grayscale ink checks (`non_white_ratio`) cleanly in `28–151 ms` (`MIT-CMU`). | Lightweight, standard Python imaging library bundled natively with both `pdfplumber` and `pypdfium2`. | CPU raster bound only (no native PDF understanding — receives rendered bitmap from PDFium). | Zero maintenance burden; removes any temptation to call slow/paid Vision LLMs for basic crop regions. |
| **5. CPU-Only PyTorch (`torch==2.15.0+cpu`)** | Pre-installing `--index-url .../whl/cpu` yielded **`0` `nvidia-*`/`cuda` packages** across 110 deps on this GPU-less Intel i7 host. | Eliminates multi-GB proprietary NVIDIA binary bloat (`LicenseRef-NVIDIA-Proprietary`) and prevents broken CUDA init errors on developer laptops. | Slow inference (`1.75–6.15 s/p`, saturating `~3.3` CPU cores). | Strictly required on CPU-only dev hardware and zero-paid-spend deployments; GPU index remains trivial Dockerfile swap later. |
| **6. Disabled OCR (`do_ocr=False`) in V1 Primary** | Born-digital PDFs passed cleanly at `99.9%+` printable ratio; enabling `RapidOCR` added `~28–47 s` per paper and helped push multi-model RAM to `4.7 GiB` `VmHWM`. | Prevents wasting CPU cycles running ONNX text detection over vector figures/fonts when crisp selectable text already exists (`FR-02-008` rejects scanned PDFs). | Scanned/image-only PDFs return `rejected_scanned` until an explicit OCR tier (V2+) is added. | Huge latency & memory win for V1 MVP; keeps `ToUnicode` gate decisive. |
| **7. Persistent Idle Parser Worker** | Cold-starting `poc01-docling` spent **`~75–80 s`** just importing libraries and loading 770 model tensors (`82.0 s` 2p vs `6.8 s` warm). | Amortizes model load once at container boot instead of paying `~80 s` tax per paper upload. | Holds `~1.2–2.0 GiB` resident memory idle while alive (`concurrency=1` caps ceiling). | Mandatory for responsive UX on asynchronous ingestion jobs (`T-03-03`); ephemeral per-job containers only fit infrequent serverless bursts. |
| **8. Docker `--network=none` + `--read-only` Isolation** | Verified `Errno 101` (TCP), `gaierror -3` (DNS), `Errno 30` (rootfs RO), `uid=10001`, and zero host secrets/files accessible inside container. | Blocks SSRF exfiltration and RCE filesystem tampering if a crafted malicious PDF exploits a C++/Python parser parser bug (`ADR-008`). | Requires pre-baking HF/Docling weights at build time (`HF_HUB_OFFLINE=1`) and host-side staging IPC. | Non-negotiable security boundary for hostile user file parsing. |
| **9. Strict Memory/PID/CPU Caps (`--memory=3g --memory-swap=3g`)** | Host WSL2 Docker VM only has **`7.601 GiB`** total RAM; unbounded concurrent Docling workers hit `4.7 GiB` `VmHWM` alone. | Prevents one runaway/crafted PDF from swap-thrashing Windows or crashing PostgreSQL/`api`/`web`. | Caps below `2 GiB` cause Linux OOM kill (`exit 137`) on Docling (`512m`–`1536m` tested). | Enforcing `3g` + `concurrency=1` leaves `~4.6 GiB` headroom for core V1 stack. |
| **10. Exclusion of `PyMuPDF`** | PyPI metadata confirmed `GNU AFFERO GPL 3.0` (`AGPLv3`) or Commercial license (`ADR-004`). | Protects PaperLens AI from viral SaaS copyleft triggers (`AGPLv3` network trigger) or commercial licensing fees (`0` budget policy). | Lost MuPDF's notoriously fast C extraction speed (~10x faster than `pdfminer`). | `pypdfium2` (`BSD/Apache`) covers raw extraction & cropping speed cleanly with zero AGPL risk. |

---

## 7. Interpreting the Measured Benchmark Numbers

When reading POC-01 metrics in [POC-01_DOCUMENT_INTELLIGENCE.md](../../docs/validation/POC-01_DOCUMENT_INTELLIGENCE.md), keep four systems principles in mind:
1. **`VmHWM` vs. `cgroup memory.peak` (`benchmark_runner.py` `L1128-L1129`):**
   - `VmHWM` is the **Python process's own** peak physical RAM. In `docling_cold_single` (`1706.03762.pdf`), `VmHWM = 1,965.88 MiB` while `cgroup_mem_peak = 1,655.88 MiB`? Wait—why can `memory.peak` track slightly differently or exceed `VmHWM` (`4,096 MiB` vs `4,707 MiB` swap/file cache accounting)? Because Linux **cgroup v2 `memory.peak` charges page cache + anonymous RSS across all child threads**, up to the container's `--memory=4g` limit (`4096.0 MiB`), while `VmHWM` sums resident working set history (or shared memory mappings). Note `docling_full_results.json` cached all **three** `_DOCLING_CACHE` pipelines (`default_no_ocr`, `pypdfium_no_ocr`, `default_with_ocr`) inside one process, hitting `4,096 MiB` (`--memory=4g` ceiling), whereas an isolated single-converter run peaked at `1,655.9 MiB`–`2,011.6 MiB`!
2. **Why `cpu_pct_approx` Reached `329.3%`:**
   - `cpu.stat`'s `usage_usec` sums CPU nanoseconds across **all** cores. With `--cpus=4` and `OMP_NUM_THREADS=4`, `329.3%` means Docling's PyTorch/ONNX C++ operators saturated **~3.3 CPU cores concurrently**.
3. **Why `1706.03762.pdf` (15p) Was ~5.3x Slower Than `large_50p_heavy.pdf` (50p) in `pdfplumber`:**
   - `hybrid_pdfplumber_pypdfium2` took **`27,038 ms`** on 15-page `1706.03762.pdf` vs only **`5,073 ms`** on 50-page `large_50p_heavy.pdf`! Because *Attention Is All You Need* draws its architecture diagrams using **thousands of individual TikZ vector lines/curves/rects** inside PDF content streams—`pdfminer.six` inspects every Python object (`page.rects`, `page.find_tables()`), creating huge per-object pure-Python overhead, whereas `large_50p_heavy.pdf` holds bitmap raster XObjects with few vector paths!
4. **What `exit_code: 137` Means:**
   - In POSIX/Docker, exit code `128 + N` means terminated by signal `N`. `137 = 128 + 9` = **`SIGKILL` from the Linux kernel cgroup OOM killer**, triggered deterministically because `--memory-swap` equaled `--memory`.

---

## 8. Real Failure & Debugging Scenarios Observed

Every tricky engineering edge case discovered during actual POC-01 execution (gold material for STAR-format interview stories):

1. **Broken Absolute-Count `ToUnicode` Heuristic Misclassified Valid ArXiv Papers:**
   - *Symptom:* `1706.03762.pdf` (`99.95%` printable) and `2005.11401.pdf` (`99.91%` printable) initially got flagged `partial_or_defective_tounicode`.
   - *Root Cause:* Checking `total_pua > 10 or total_ctrl > 10` (`> 10` absolute chars) triggered on ~15 LaTeX math symbol glyphs scattered across a 69,000-character 19-page document.
   - *Fix:* Replaced raw counts with **ratios** (`bad_ratio > 0.05 or cid_ratio > 0.05` alongside `doc_printable_ratio < 0.85 or min_page_printable_ratio < 0.70`, `L213-L220`), proving why length-normalized thresholds are essential across varying document sizes.
2. **Docling `export_to_markdown()` Escaped Underscores (`ORDER\_01:`):**
   - *Symptom:* Initial `score_result` reported `markers_found: "0/15"` on `docling_default_no_ocr` even though `text_chars` was `1,229`.
   - *Root Cause:* Markdown renderers escape `_` into `\_` (`ORDER\_01:`, `sqrt(d\_k)`) so italics don't trigger in CommonMark! Naive string matching failed literally against escaped underscores.
   - *Fix & Architectural Rule:* Verified in [diag_inspect.py](../../evals/poc01/diag_inspect.py#L14-L44) (`15/15`, `0` inversions) and ruled in `ADR-015` that production ingestion **must read `doc.iterate_items()` structured block text** rather than escaped Markdown!
3. **`pdfplumber` Default `x_tolerance=3.0` Glued Words Together (`"Figure1:"` / `"Table1:"`):**
   - *Symptom:* `hybrid` and `pdfplumber_raw` scored `7/9` (`missed_arxiv_markers: ["Table 1", "Figure 1"]`) on `1706.03762.pdf` while `pypdfium2_raw` scored `9/9`.
   - *Root Cause:* Tight LaTeX kerning made the space after `"Figure"` / `"Table"` narrower than `pdfplumber`'s 3-pt threshold (`diag_light_text.json`). Tuning **`x_tolerance=1.5`** restored `"Figure 1"` and `"Table 1"` immediately (`diag_inspect.py` `L68-L76`).
4. **Aligned Multi-Column Y-Coordinates Fooled Naive Spanning-Line Detection:**
   - *Symptom:* `hybrid_pdfplumber_pypdfium2` suffered `6` reading-order inversions on `two_column_synth.pdf`.
   - *Root Cause:* Grouping words horizontally *before* column splitting merged Left Column `ORDER_04` (`y=646`) and Right Column `ORDER_08` (`y=646`) across a 42-pt gutter into one pseudo-spanning line. Even `diag_inspect.py`'s `_group_continuous_spans(max_gap=16.0)` retained edge sensitivity around wide column headings near center gutters (`ph*0.45` cutoff), demonstrating empirically why ML layout detection (`Docling`) beats brittle geometric rules.
5. **PyPI Default PyTorch Pulled Proprietary CUDA Wheels & Transient Sleep Hash Mismatch:**
   - Installing `docling` straight from PyPI pulls 12 `LicenseRef-NVIDIA-Proprietary` wheels; pre-installing from PyTorch's CPU wheel index eliminated them completely (`Dockerfile.docling` `L21-L27`), while `--mount=type=cache` + `--retries 10` recovered cleanly after a laptop sleep interrupted `dill-0.4.1` SHA-256 verification.
6. **Non-Root Container Hardening Surprised the Probe Script Itself:**
   - Under `uid=10001` and `--cap-drop=ALL`, Python 3.11 `Path("/root/.gemini").exists()` raised `PermissionError` rather than returning `False` — fixed cleanly via `try/except OSError` (`L128-L132`).

---

## 9. Interview Preparation: Questions & Project-Specific Answers

1. **Q (AI / GenAI Engineer): Why did PaperLens AI benchmark deterministic PDF cropping + Docling instead of sending every PDF page image to a multimodal Vision LLM?**
   - *Project Answer:* Sending 15–50 pages per uploaded paper as images to external Vision APIs violates our `0`-paid-API budget, burns free-tier rate limits (`RPM`/`TPM`/`RPD`), adds minutes of API latency, breaks strict local/zero-consent reading (`DEC-007`), and loses deterministic exact character offsets needed for hover concept spans (`FR-04-001`). Instead, `POC-01` proved `Docling` (MIT) + `pypdfium2` extract crisp hierarchy + 150/200 DPI lossless crops (`64–460 ms`) 100% locally offline under `--network=none`.
2. **Q (RAG / GenAI Engineer): How does bad two-column reading order or broken `ToUnicode` mappings corrupt a RAG pipeline downstream?**
   - *Project Answer:* If a parser reads across columns horizontally (`ORDER_04` merged with `ORDER_08`), semantic chunkers embed half of an Introduction sentence concatenated onto half an Architecture claim—destroying embedding similarity AND grounding `[C#]` citations in gibberish. Worse, defective `/ToUnicode` CMaps silently map visible glyphs to PUA (`\uE001`) or control characters (`\x0001`), poisoning full-text indexes (`tsvector`) and embeddings with zero visible crash. Our ratio-based `analyze_tounicode_quality()` (`< 0.85` doc / `< 0.70` min page) stops poisoned chunks from ever entering `embeddings`.
3. **Q (AI Systems Engineer): Explain the architecture choice between `Docling` vs `pypdfium2` + `pdfplumber` using your actual latency and memory measurements.**
   - *Project Answer:* There was no single winner across all constraints: `Docling` won structural fidelity (`15/15` 2-col order with `0` inversions, `9/9` & `8/8` arXiv markers, TableFormer structured grids) **but** required a `1.82 GiB` container, `82–178 s` cold boot, `1.75–6.15 s/p` warm CPU time, and got OOM-killed (`137`) below `2 GiB`. Conversely, `pypdfium2` took `627 ms` (`12.5 ms/p`) on 50 pages and cropped figures in `~80 ms`, while `hybrid` survived `--memory=256m` (`161 MiB` peak). So `ADR-015` splits roles: `pypdfium2` handles fast preflight + deterministic 150/200 DPI cropping, persistent single-concurrency `Docling` (`--memory=3g`) parses structure asynchronously, and tuned `pdfplumber` (`x_tolerance=1.5`) acts as OOM/timeout fallback.
4. **Q (Security / Infrastructure Engineer): Why run the PDF parser inside `--network=none --read-only --cap-drop=ALL` rather than calling `Docling` directly inside FastAPI or Celery workers?**
   - *Project Answer:* Complex C++ PDF engines (`PDFium`, `docling-parse` C++ QPDF/bitmap decoders, fonts) process untrusted binary files with historically large attack surfaces. If FastAPI or a DB worker parses inline, any memory corruption or parser vulnerability accesses PostgreSQL credentials, `.env` API keys, internal Docker networks, and writable storage (`ADR-008`). By running the parser with `uid=10001`, `--network=none` (verified `Errno 101`), `--read-only` (`Errno 30`), `--cap-drop=ALL`, and read-only fixture mounts, even arbitrary code execution inside parsing cannot exfiltrate data or tamper with persisted state.
5. **Q (Backend / Performance Engineer): How did you distinguish a cold-start bottleneck from per-page runtime cost, and what production design change did that force?**
   - *Project Answer:* Measuring `cold_single` vs repeated `warm` runs showed `two_column_synth.pdf` (2p) took `82.0 s` in a fresh container (`load weights 770 tensors`) vs `6.8 s` warm, proving `~75 s` fixed model-loading overhead! Spawning a fresh Docker container per PDF upload would stall queues; therefore, `POC-01` recommends one **long-lived, persistent idle `--network=none` parser worker** keeping weights warm in memory at `concurrency = 1`.
6. **Q (AI Governance / Licensing): Why inspect all 110 transitive packages *inside* the built container rather than trusting top-level `MIT` badges?**
   - *Project Answer:* Top-level package `docling` is `MIT`, yet PyPI dependency resolution defaulted `torch` to pulling 12 `LicenseRef-NVIDIA-Proprietary` CUDA packages on Linux, and alternative PDF libraries like `PyMuPDF` carry `GNU AFFERO GPL 3.0` (`AGPLv3` — triggered even over network SaaS!). Inspecting `importlib.metadata` distributions *inside the built image* proved both zero `nvidia-*` contamination and zero `GPL`/`AGPL` drift (`0/110` and `0/12`).
7. **Q (Document AI / Debugging): Tell me about a tricky coordinate or text-normalization bug you caught empirically and how you fixed it.**
   - *Project Answer:* Two bugs stand out: First, on `Rotate=90` landscape pages (`rotated_landscape_synth.pdf`), unrotated PDF MediaBox coordinates `[180, 300, 420, 460]` must permute axes clockwise (`rx = ny`, `ry = nx`) to match PDFium's rendered bitmap—yet `pdfplumber` and `PyPdfiumDocumentBackend` emit boxes in already-rotated display coordinates (`0.424` IoU against raw MediaBox!). Recording explicit coordinate space provenance prevents clipped crops. Second, `doc.export_to_markdown()` escaped underscores (`ORDER\_01:`), masking valid extractions as `0/15` misses until checked via `iterate_items()`.

---

## 10. Suggested Hands-On Exercises (Read-Only / Offline Safe)

All exercises use existing saved files and zero Docker/API/paid resources:
1. **Exercise 1 — Trace Coordinate Math by Hand:** Open [generate_fixtures.py](../../evals/poc01/generate_fixtures.py#L433-L446) and plug `rot90_fig` (`bbox_pdf=[180, 300, 420, 460]`, `mediabox=[0, 0, 612, 792]`, `rotate=90`) into `pdf_bbox_to_rotated_pixels` ([benchmark_runner.py](../../evals/poc01/benchmark_runner.py#L949-L1001)) using `px_w=2200, px_h=1700` (`200 DPI`). Verify your math outputs width `445 px` and height `667 px` (`POC-01` measured `[445, 667]`).
2. **Exercise 2 — Compare Light vs. Docling Cold & Warm Outputs:** Run a read-only Python one-liner reading `.eval_cache/poc01/results/light_full_results.json` and `docling_full_results.json` to compare exact `ms_per_page_median` across `2col`, `1706.03762`, `2005.11401`, and `large_50p_heavy`.
3. **Exercise 3 — Inspect Generated Crop PNGs:** Open `.eval_cache/poc01/results/crops/rotated_landscape_rot90_fig_200dpi.png` and `arxiv_1706_03762_arxiv_fig_1_p3_200dpi.png` visually to verify zero clipping around edges.
4. **Exercise 4 — Explain the XY-Cut Failure Case:** Read [diag_inspect.py](../../evals/poc01/diag_inspect.py#L80-L137) alongside [generate_fixtures.py](../../evals/poc01/generate_fixtures.py#L346-L403) and identify why `two_column_gapfix_ablation` still recorded `inversions: 6` (hint: inspect which words cross `gutter` vs Page 2 `ph*0.45` and `cutoff`).

---

## 11. Recommended Order for Studying the Code

Follow this bottom-up reading sequence (~45–60 minutes total):
1. **Fixtures First ([generate_fixtures.py](../../evals/poc01/generate_fixtures.py#L20-L189), [L419-L505](../../evals/poc01/generate_fixtures.py#L419-L505), [ground_truth_synth.json](../../evals/fixtures/ground_truth_synth.json)):** Understand PDF content streams, `/ToUnicode` CMaps (`FBAD`), and MediaBox vs `/Rotate 90`.
2. **Eval Governance ([fetch_arxiv_eval.py](../../evals/poc01/fetch_arxiv_eval.py#L1-L80), [manifest.json](../../evals/manifest.json), [.gitignore](../../.gitignore)):** See `ADR-011` non-redistribution compliance.
3. **Container Security & Packaging ([Dockerfile.light](../../evals/poc01/Dockerfile.light), [Dockerfile.docling](../../evals/poc01/Dockerfile.docling), [run_poc01_docker.ps1](../../evals/poc01/run_poc01_docker.ps1#L49-L89)):** Inspect CPU PyTorch isolation, offline HF model baking, and Docker sandboxing flags.
4. **Core Gates & Security Probes ([benchmark_runner.py](../../evals/poc01/benchmark_runner.py#L25-L278)):** Read cgroup probes, package license auditing, `analyze_tounicode_quality`, `preflight_pdf_bytes`, and `bbox_iou`.
5. **Parser Implementations ([benchmark_runner.py](../../evals/poc01/benchmark_runner.py#L283-L847)):** Compare raw PDFium vs raw pdfplumber vs XY-cut hybrid vs Docling backends.
6. **Cropping, Profiling & CLI Flow ([benchmark_runner.py](../../evals/poc01/benchmark_runner.py#L852-L1284)):** Study rotation math, `measure_call`, and `main()`.
7. **Diagnostics & Conclusions ([diag_inspect.py](../../evals/poc01/diag_inspect.py), [POC-01_DOCUMENT_INTELLIGENCE.md](../../docs/validation/POC-01_DOCUMENT_INTELLIGENCE.md), [DECISION_LOG.md](../../docs/DECISION_LOG.md#L47-L51)).**

---

## 12. Known Limitations & Unimplemented Capabilities (Honest Scope)

- **Benchmark Runner Limitations:** `x_tolerance=1.5` was proven in `diag_inspect.py` (`diag_light_text.json`) rather than re-running the entire 8-minute `poc01-light` suite; `two_column_gapfix_ablation` inside `diag_inspect.py` still showed `6` inversions on synthetic two-column geometry; `docling-parse` (`default`) failed to tag headings on unembedded Base14 synthetic fonts (`heading_count=0`).
- **Missing Fixture Edges Slated for Phase 03:** Physical `> 25 MiB` upload HTTP `413` streaming abort and password-encrypted PDFs are coded at preflight/API spec level (`MAX_BYTES_V1`, `FR-02-008`) but deferred to full worker/upload tests (`T-03-02`, `T-03-03`); `docling_default_with_ocr` skipped 50p `large_50p_heavy.pdf`.
- **No Production Worker IPC or DB Tables Yet:** Persistent worker stdin/socket framing, `240 s` supervisor timeouts, automatic fallback retry from `exit 137` -> `pdfplumber`, top-left display-box coordinate unification, PostgreSQL `sections`/`blocks`/`assets` storage, chunking, embeddings, and hover spans are intentionally **not** part of `POC-01`.
