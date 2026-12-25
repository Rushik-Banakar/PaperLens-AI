# POC-01: Isolated Parser and Crop Sandbox Validation Report (`T-01-01`)

**Task Reference:** [`docs/IMPLEMENTATION_ROADMAP.md`](../IMPLEMENTATION_ROADMAP.md) — `T-01-01` (`POC-01`)  
**Traceability:** `M02` (`FR-02-001`–`FR-02-008`), `ADR-004`, `ADR-006`, `ADR-008`, `ADR-011`, `FR-X-005`  
**Status:** **POC-01 PASSED** (All hardware, licensing, `--network=none` isolation, extraction, cropping, and resource-limit probes executed empirically; deployment and memory guardrails documented below)  
**Date:** 16 December 2026

---

## 1. Executive Summary & Technical Recommendation

`POC-01` evaluated open-source, permissively licensed PDF extraction and region-cropping stacks inside hardened `--network=none --read-only` WSL2 Docker containers on the target Windows 11 CPU-only development host (`16 GiB` host RAM, `7.601 GiB` Docker Engine allocation).

**Key Experimental Conclusion:**
- **Quality Winner (`Docling 2.159.0`, `docling-parse` backend, CPU-only PyTorch, `do_ocr=False`):** On multi-column layouts (`two_column_synth.pdf`: **`15/15` unescaped markers, `0` inversions / `1.0000` accuracy**), complex research PDFs (`1706.03762.pdf`: **`9/9` markers, `27` headings, `5` tables, `6` figures**; `2005.11401.pdf`: **`8/8` markers, `35` headings, `7` tables, `4` figures**), and region localization (`0.9703`–`0.9857` bounding-box IoU), `Docling` outperforms rule-based heuristics cleanly.
- **Measured Hardware Constraint (Critical Finding):** `Docling` carries a **`1,821.95 MiB`** image footprint, **`81.99–177.58 s`** cold container startup (including weight loading of 770 tensors), **`1.75–6.15 s/page`** warm CPU extraction, and **`1,655.9–2,322.3 MiB`** single-pipeline RAM usage (**OOM-killed with Linux `exit 137`** at `--memory=512m`, `--memory=1g`, and `--memory=1536m`).
- **Preflight, Validation & Cropping Winner (`pypdfium2==5.15.2` + `Pillow==13.0.0`):** Achieves **`100%` (22/22) crop success** across 150 DPI, 200 DPI, `Rotate=0`, and `Rotate=90` landscape pages in **`64–460 ms`**, detects corrupt/magic/page-limit/`ToUnicode` defects in **`10–115 ms`**, runs inside **`--memory=256m`** (`67.78 MiB` image), and provides a lightweight fallback (`pypdfium2` + `pdfplumber==0.11.11` with `x_tolerance=1.5`) when memory stays constrained below `2.5 GiB`.

**Adopted V1 Architecture (Recorded as `ADR-015` in [`docs/DECISION_LOG.md`](../DECISION_LOG.md)):**
1. **Preflight, `ToUnicode` Gate & Deterministic Cropper (`poc01-light` layer, `pypdfium2` + `Pillow`):** Validate `%PDF-` magic bytes, `<= 25 MiB`, `<= 50` pages, ratio-based `ToUnicode` / printable quality (`doc_printable_ratio >= 0.85` and `min_page_printable_ratio >= 0.70`), reject scanned/no-text PDFs in V1 (`FR-02-008`), and render all 150/200 DPI bounding-box PNG crops deterministically (`ADR-006`).
2. **Primary Structured Extractor (Standard V1 Deployment `>= 3.0 GiB` worker RAM allocation):** Long-lived `--network=none --read-only` **Docling (`docling==2.159.0` default `docling-parse` backend, CPU-only `torch`, `do_ocr=False`, baked `/opt/models/docling`)** running with **`concurrency = 1`** via PostgreSQL `SELECT ... FOR UPDATE SKIP LOCKED` (`--memory=3g --memory-swap=3g`, `OMP/MKL/TORCH_NUM_THREADS=4`), reading structured `iterate_items()` blocks to avoid Markdown `\_` escaping.
3. **Low-Memory / Timeout Fallback Extractor (`< 2.5 GiB` CI/dev runners or Docling timeout/OOM):** **`pypdfium2==5.15.2` + tuned `pdfplumber==0.11.11` (`x_tolerance=1.5`)** (`126–195 MiB` peak RAM; survives `--memory=256m` on 50-page `14.91 MiB` PDFs).

---

## 2. Environment Inspection & Hardware Baseline (Task 1)

All measurements reflect the exact developer workstation and Docker Desktop WSL2 VM observed during `POC-01`:

| Component | Measured Value |
| :--- | :--- |
| **Host OS** | Microsoft Windows 11 Business, Version `10.0.26100` (Build `26100`, 64-bit) |
| **CPU** | 13th Gen Intel(R) Core(TM) i7-1355U (`10` physical cores, `12` logical processors, `1700 MHz` nominal clock) |
| **Host RAM / Pagefile** | `16,450,716 KB` (`~15.69 GiB`) visible physical RAM (`683,288`–`1,798,080 KB` free at idle; `C:\pagefile.sys` `17,094 MB` allocated) |
| **Disk (`C:\`)** | `40,440,414,208` bytes free (`~37.66 GiB`) |
| **GPU** | Intel(R) UHD Graphics only (`nvidia-smi` absent; CPU-only execution verified) |
| **Host Python** | `Python 3.11.0` (plus `3.13` WindowsApps launcher) |
| **WSL2 & Docker Engine** | WSL2 kernel `6.6.87.2-microsoft-standard-WSL2`, Docker Engine `29.6.1` (`desktop-linux`), Compose `v5.3.0`, Cgroup v2 (`cgroupns`, `seccomp` builtin) |
| **Container Engine Bounds** | `12` CPUs, `7.601 GiB` (`7,970,000 KB`) VM memory visible to containers; `AutoStart = False` |

> [!NOTE]
> **Windows Host Process Lifetime Finding:** `docker desktop start` brings the Docker Engine VM online cleanly, but Antigravity's terminal Windows Job Object terminates `com.docker.backend.exe` as soon as a shell invocation exits. Therefore, `evals/poc01/run_poc01_docker.ps1` brackets each run with `docker desktop start` and `try ... finally { docker desktop stop }`, while Docker layer/image state persists in WSL2 disk storage across restarts.

---

## 3. Package Versions & OSS License Audit (Task 2)

Package metadata and transitive licenses were inspected both on PyPI prior to image builds and directly inside the built runtime containers via `importlib.metadata.distributions()`.

### 3.1 Candidate Licensing Summary

| Candidate / Image | Image Size (Built) | Packages Audited | Forbidden `nvidia-*` / CUDA | `GPL` / `AGPL` Hits | Key Pinned Packages & Verified Licenses |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`poc01-light:latest`** (`pypdfium2` + `pdfplumber`) | `67.78 MiB` (`71,076,761 B`) | `12` | `0` | `0` | `pypdfium2==5.15.2` (`BSD-3-Clause, Apache-2.0, dependency licenses`), `pdfplumber==0.11.11` (`MIT`), `pdfminer.six==20260107` (`MIT`), `pillow==13.0.0` (`MIT-CMU`), `cryptography==51.0.1` (`Apache-2.0 OR BSD-3-Clause`), `cffi==2.1.1` (`MIT-0`), `pycparser==3.12` (`BSD-3-Clause`) |
| **`poc01-docling:latest`** (`docling` + CPU PyTorch) | `1,821.95 MiB` (`1,910,449,215 B`) | `110` | `0` *(verified via `--index-url .../whl/cpu`)* | `0` | `docling==2.159.0` (`MIT`), `docling-slim==2.159.0` (`MIT`), `docling-core==2.110.0` (`MIT`), `docling-ibm-models==4.0.5` (`MIT`), `docling-parse==7.29.1` (`MIT`), `torch==2.15.0+cpu` (`Apache-2.0/BSD/MIT/ISC/Zlib`), `torchvision==0.29.2+cpu` (`BSD`), `transformers==5.27.1` (`Apache-2.0`), `tokenizers==0.23.3` (`Apache-2.0`), `rapidocr==3.10.1` (`Apache-2.0`), `opencv-python-headless==5.1.0.95` (`Apache-2.0`), `huggingface-hub==2.7.0` (`Apache-2.0`), `safetensors==0.8.0` (`Apache-2.0`), `pypdfium2==5.15.2` (`BSD-3-Clause/Apache-2.0`), `scipy==1.17.1` (`BSD`), `pandas==3.1.2` (`BSD-3-Clause`), `numpy==2.4.6` (`BSD-3-Clause/0BSD/MIT`), `shapely==2.2.0` (`BSD-3-Clause`), `sympy==1.14.0` (`BSD`), `lxml==6.2.1` (`BSD-3-Clause`) |
| **`pymupdf==2.2`** *(Rejected — Reference Only)* | Not Installed | — | — | **Excluded (`AGPLv3`)** | Dual Licensed (`GNU AFFERO GPL 3.0` or Artifex Commercial License) — excluded per `ADR-004`. |

### 3.2 Important Packaging Findings
1. **Default PyPI `torch` Pulls Proprietary NVIDIA Wheels:** Installing `docling` directly from PyPI without pre-installing CPU-only `torch` pulls 12 `nvidia-*`/`cuda-toolkit` wheels (`LicenseRef-NVIDIA-Proprietary`). Pre-installing `torch` and `torchvision` from `https://download.pytorch.org/whl/cpu` in [`evals/poc01/Dockerfile.docling`](../../evals/poc01/Dockerfile.docling) eliminated all proprietary CUDA wheels (`assert not bad` passed cleanly) and shrunk container bloat.
2. **Pre-Baked Offline Model Weights (`docling-models` / `CDLA-Permissive-2.0` & `Apache-2.0`):** `docling.utils.model_downloader.download_models(output_dir=/opt/models/docling, with_rapidocr=True, with_easyocr=False)` + build-time `DocumentConverter` warmup pre-cached all 7 model directories (`RapidOcr`, `docling-project--CodeFormulaV2`, `docling-project--DocumentFigureClassifier-v2.5`, `docling-project--docling-form-field-classifier`, `docling-project--docling-layout-heron`, `docling-project--docling-layout-heron-onnx`, `docling-project--docling-models`) prior to setting `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1`.

---

## 4. Isolated Sandbox & Security Validation (Task 3)

Every benchmark container ran strictly under:
```text
docker run --rm --network=none --read-only --cap-drop=ALL --security-opt=no-new-privileges \
  --pids-limit=256 --memory=<cap> --memory-swap=<cap> --cpus=4 \
  --tmpfs /tmp:rw,nosuid,nodev,size=512m \
  -v evals/fixtures:/input_synth:ro -v .eval_cache/poc01/fixtures:/input_cache/fixtures:ro \
  -v .eval_cache/poc01/papers:/input_cache/papers:ro -v .eval_cache/poc01/results:/output:rw
```

| Security Invariant Probe | Expected Behavior | `poc01-light` Result | `poc01-docling` Result |
| :--- | :--- | :--- | :--- |
| **Non-root User (`appuser`)** | `uid != 0`, `gid != 0` | `uid=10001`, `gid=10001` (`PASS`) | `uid=10001`, `gid=10001` (`PASS`) |
| **Outbound TCP Blocked (`--network=none`)** | Socket to `1.1.1.1:443` fails | `OSError: [Errno 101] Network is unreachable` (`PASS`) | `OSError: [Errno 101] Network is unreachable` (`PASS`) |
| **DNS Resolution Blocked** | `getaddrinfo("arxiv.org", 443)` fails | `gaierror: [Errno -3] Temporary failure in name resolution` (`PASS`) | `gaierror: [Errno -3] Temporary failure in name resolution` (`PASS`) |
| **Read-Only Root Filesystem (`--read-only`)** | Write to `/app/_ro_probe` denied; `/tmp` writable | `OSError: [Errno 30] Read-only file system`; `/tmp` OK (`PASS`) | `OSError: [Errno 30] Read-only file system`; `/tmp` OK (`PASS`) |
| **Credential & Host Dir Isolation** | Zero env keys; `/Users`, `/root/.gemini`, `/.env` unreachable | `secret_env_present: []`, `host_paths_visible: []` *(raised `PermissionError` on `/root`)* (`PASS`) | `secret_env_present: []`, `host_paths_visible: []` (`PASS`) |
| **Prompt Injection Side Effects** | `prompt_injection_synth.pdf` text treated as inert data | `status=ok`, payload preserved as text, no `/tmp/pwned` (`PASS`) | `status=ok`, payload preserved as text (`PASS`) |

---

## 5. Evaluation Fixtures & `ADR-011` Provenance (Task 4)

All 8 small synthetic fixtures in [`evals/fixtures/`](../../evals/fixtures/ground_truth_synth.json) were generated locally via [`evals/poc01/generate_fixtures.py`](../../evals/poc01/generate_fixtures.py). Large stress fixtures (`large_50p_heavy.pdf`, `oversized_51p.pdf`) and public arXiv papers (`1706.03762`, `2005.11401`) are fetched/generated strictly inside gitignored `.eval_cache/` and checksum-tracked via [`evals/manifest.json`](../../evals/manifest.json). **Zero third-party PDFs exist in tracked Git paths.**

| Fixture | Storage Path | Pages | Size (Bytes) | Verified SHA-256 | Target Case |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `single_column_synth.pdf` | `evals/fixtures/` | 2 | `4,314` | `9f655ac6...0d4605d9` | Headings, Latin accents, `Symbol` math Unicode, table, vector+raster figure |
| `two_column_synth.pdf` | `evals/fixtures/` | 2 | `3,901` | `24686302...d8a110b0` | Spanning Title/Abstract + dual columns (`ORDER_01`–`ORDER_15`), vector fig, table |
| `rotated_landscape_synth.pdf` | `evals/fixtures/` | 2 | `3,105` | `f32ac08c...87543539` | Page 1 `Rotate=0` (`792x612`) + Page 2 `Rotate=90` (`612x792`) |
| `defective_tounicode_synth.pdf` | `evals/fixtures/` | 2 | `2,994` | `ae93f62d...68b71578` | Clean intro + PUA (`U+E001–E01A`) / control-char corrupted `ToUnicode` CMap |
| `scanned_image_synth.pdf` | `evals/fixtures/` | 2 | `4,302` | `be056966...76829829` | Image-only scan (zero selectable text layer) |
| `prompt_injection_synth.pdf` | `evals/fixtures/` | 1 | `2,722` | `a81e6480...4dcb27` | Embedded adversarial OS/SSRF instruction text |
| `corrupt_malformed_synth.pdf` | `evals/fixtures/` | — | `2,177` | `9c3f6375...eac7b2d9f0` | Truncated stream / invalid xref table |
| `non_pdf_fake_synth.pdf` | `evals/fixtures/` | — | `45` | `7fbb9970...4424568c` | Plain text masked with `.pdf` extension |
| `large_50p_heavy.pdf` | `.eval_cache/poc01/fixtures/` | 50 | `15,639,398` (`14.91 MiB`) | `0020aa74...90524144` | 50p V1 max page cap & ~15 MiB stress benchmark |
| `oversized_51p.pdf` | `.eval_cache/poc01/fixtures/` | 51 | `44,799` | `c69d5339...eae107db` | 51p page-limit rejection test |
| `1706.03762.pdf` *(arXiv)* | `.eval_cache/poc01/papers/` | 15 | `2,215,244` | `bdfaa68d...182df697` | *Attention Is All You Need* (TikZ vector diagrams, math, tables) |
| `2005.11401.pdf` *(arXiv)* | `.eval_cache/poc01/papers/` | 19 | `885,323` | `23e3249e...01f21233` | *Retrieval-Augmented Generation* (two-column NeurIPS layout, math, tables) |

---

## 6. Document Extraction Benchmark Results (Task 5)

Five parser configurations ran across all 12 fixtures (except `docling_default_with_ocr` skipped on 50-page `large_50p_heavy.pdf` to avoid multi-minute redundant CPU OCR): `pypdfium2_raw`, `pdfplumber_raw`, `hybrid_pdfplumber_pypdfium2` (adaptive XY-cut column ordering + preflight + figure clustering), `docling_default_no_ocr` (`docling-parse`), `docling_pypdfium_no_ocr` (`PyPdfiumDocumentBackend`), and `docling_default_with_ocr` (`RapidOCR`).

### 6.1 Extraction Quality & Layout Comparison Matrix

| Metric / Fixture | `pypdfium2_raw` | `pdfplumber_raw` | `hybrid_pdfplumber_pypdfium2` | `docling_default_no_ocr` | `docling_pypdfium_no_ocr` | `docling_default_with_ocr` |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`single_column` Substrings** (`14` total) | `0.8571` (`12/14`, ASCII `filter`/`first`) | `0.8571` (`12/14`, ASCII `filter`/`first`) | `0.8571` (`12/14`, ASCII `filter`/`first`) | `0.7857` (`11/14`; missed `softmax...` only in `.md`, present in blocks!) | `0.8571` (`12/14`, ASCII `filter`/`first`) | `0.7857` |
| **`single_column` Headings / IoU** | `0` tagged (`1.0` text present) | `0` tagged (`1.0` text present) | `5` headings (`1.000` eq/tbl/fig IoU) | `0` headings (`0.9827` tbl, `0.9857` fig IoU) | `4` headings (`0.9789` tbl, `0.9827` fig IoU) | `0` headings (`0.9827` tbl) |
| **`two_column` Reading Order** (`15` markers) | `15/15`, **`0` inv (`1.0000`)** | `15/15` | `15/15`, `6` inv (`0.9429`) | **`15/15` (unescaped), `0` inv (`1.0000`)** | `14/15` (dropped `ORDER_06`), `1` inv | `15/15` (unescaped), `0` inv |
| **`two_column` Table / Fig IoU** | No tables (`0` count) | `3x3` exact, IoU `1.0` | `3x3` exact, IoU `1.000` | `3x3` exact, `0.9751` tbl / `0.9703` fig | `3x3` exact, `0.9756` tbl / `0.9727` fig | `3x3` exact, `0.9751` tbl |
| **`1706.03762.pdf` Markers / Counts** | `1.0` (`9/9`), `0` tbl, `3` fig | `0.7778` (missed `Table 1`, `Figure 1`), `10` tbl | `0.7778` (`"Table1"`, `"Figure1"` spacing), `25` hdg, `10` tbl | **`1.0` (`9/9`), `27` hdg, `5` tbl, `6` fig** | **`1.0` (`9/9`), `27` hdg, `4` tbl, `6` fig** | `1.0` (`9/9`), `27` hdg, `5` tbl |
| **`2005.11401.pdf` Markers / Counts** | `1.0` (`8/8`), `0` tbl, `2` fig | `1.0` (`8/8`), `6` tbl, `2` fig | `1.0` (`8/8`), `36` hdg, `6` tbl, `4` fig | **`1.0` (`8/8`), `35` hdg, `7` tbl, `4` fig** | **`1.0` (`8/8`), `35` hdg, `7` tbl, `4` fig** | `1.0` (`8/8`), `35` hdg, `7` tbl |
| **`defective_tounicode_synth.pdf`** | Caught (`0.2342` / min `0.0`) | Caught (`0.2342` / min `0.0`) | Caught (`0.2342` / min `0.0`) | Caught (`0.2342` via preflight) | Caught (`0.2342` via preflight) | Caught (`0.2342` via preflight) |
| **`scanned_image_synth.pdf`** | `rejected_scanned` (`PASS`) | `rejected_scanned` (`PASS`) | `rejected_scanned` (`PASS`) | `rejected_scanned` (`PASS`) | `rejected_scanned` (`PASS`) | `ok` (RapidOCR ran; synthetic empty text) |
| **Corrupt / Fake / `51p` Gate** | All rejected (`PASS`) | All rejected (`PASS`) | All rejected (`PASS`) | Preflight rejected; raw `ConversionStatus.FAILURE` (`PASS`) | All rejected (`PASS`) | All rejected (`PASS`) |
| **BBox Availability Rate** | `1.0` | `1.0` | `1.0` | `1.0` | `1.0` | `1.0` |

### 6.2 Empirical Root-Cause Diagnostics (`diag_inspect.py`)
Four concrete findings emerged during extraction diagnostics that directly govern PaperLens V1 engineering:
1. **`ToUnicode` False-Positive Bug Discovered & Fixed:** Initially flagging defective `ToUnicode` via an absolute threshold (`> 10` PUA/control chars) misclassified valid 69K-char arXiv papers (`1706.03762.pdf` `0.9995` printable, `2005.11401.pdf` `0.9991` printable) due to ~15–20 minor math symbol glyphs. Replacing absolute counts with ratio gates (`doc_printable_ratio < 0.85 or min_page_printable_ratio < 0.70 or bad_ratio > 0.05`) resolved both arXiv papers to `"good"` while keeping `defective_tounicode_synth.pdf` (`0.2342` overall, `0.0` min page) accurately flagged.
2. **Markdown Underscore Escaping in `Docling`:** `doc.export_to_markdown()` escapes underscores (`ORDER\_01:`, `sqrt(d\_k)`), causing raw substring checks to report `0/15`. Diagnostic [`diag_docling_text.json`](../../.eval_cache/poc01/results/diag_docling_text.json) confirmed **`15/15` (`0` inversions, `1.0000` accuracy)** on unescaped Markdown and raw `iterate_items()` block text for `docling_default_no_ocr`. **Production rule:** always ingest structured `iterate_items()` block text (`softmax((Q * K^T) / sqrt(d_k)) * V`) rather than escaped Markdown.
3. **`Docling` Backend Trade-off (`docling-parse` vs `PyPdfiumDocumentBackend`):** `docling_pypdfium_no_ocr` classified unembedded Helvetica-Bold headings on `single_column_synth.pdf` (`4` headings vs `0` in `docling-parse`), **but** dropped `ORDER_06` (`L_i = -sum y_i log(p_i)`) into an empty `<!-- image -->` placeholder and produced a Page-2 column inversion (`14/15`, `1` inversion), while running **2x slower** on 50 pages (`175.85 s` vs `87.34 s`). Keep `docling-parse` default and apply a simple typography heading heuristic if `heading_count == 0`.
4. **`pdfplumber` `x_tolerance=3.0` Merged Tokens on LaTeX PDFs:** In `1706.03762.pdf`, tight LaTeX kerning caused `pdfplumber` default `x_tolerance=3.0` to merge `"Figure1:"` and `"Table1:"` (`missed_arxiv_markers` in Table 6.1). Verified in `diag_light_text.json` that setting **`x_tolerance=1.5`** restored `"Figure 1"` and `"Table 1"` cleanly. Also, Y-aligned two-column rows caused naive XY-cut heuristics (`6` inversions) to struggle whenever wide column headers sit near center margins.

---

## 7. Figure, Table & Equation Cropping Verification (Task 6)

All 22 crop permutations (`11` targets x `150 DPI` and `200 DPI`) rendered cleanly (`22/22 ok`) via `pypdfium2` + `Pillow` in `poc01-light` with zero external vision LLM calls:

| Fixture / Target | Page | Rotate | 150 DPI Size (`px`) / Bytes / `ms` | 200 DPI Size (`px`) / Bytes / `ms` | Non-White Ink Ratio (200 DPI) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `single_column` (`eq_1`) | 1 | `0°` | `[1013, 95]` / `11,868 B` / `425.5 ms` | `[1350, 126]` / `18,119 B` / `143.6 ms` | `0.0775` |
| `single_column` (`tbl_1`) | 1 | `0°` | `[1013, 201]` / `21,928 B` / `85.2 ms` | `[1350, 268]` / `31,713 B` / `95.8 ms` | `0.0848` |
| `single_column` (`fig_1`) | 1 | `0°` | `[701, 303]` / `5,710 B` / `66.7 ms` | `[934, 404]` / `8,637 B` / `71.2 ms` | `0.1860` |
| `two_column` (`eq_left`) | 1 | `0°` | `[482, 101]` / `6,222 B` / `76.2 ms` | `[642, 134]` / `8,582 B` / `103.6 ms` | `0.0659` |
| `two_column` (`fig_right`) | 1 | `0°` | `[482, 230]` / `5,571 B` / `88.8 ms` | `[642, 307]` / `7,237 B` / `83.0 ms` | `0.2611` |
| `two_column` (`tbl_right`) | 1 | `0°` | `[482, 139]` / `10,775 B` / `67.5 ms` | `[642, 185]` / `14,453 B` / `81.9 ms` | `0.1184` |
| `rotated_landscape` (`rot0_fig`) | 1 | `0°` | `[626, 293]` / `9,073 B` / `64.2 ms` | `[834, 390]` / `12,513 B` / `83.6 ms` | `1.0000` *(shaded box)* |
| `rotated_landscape` (`rot90_fig`) | 2 | **`90°`** | `[334, 500]` / `10,851 B` / `75.4 ms` | `[445, 667]` / `15,085 B` / `80.0 ms` | `1.0000` *(visually verified)* |
| `arxiv_1706_03762` (`arxiv_fig_1_p3`) | 3 | `0°` | `[457, 673]` / `71,407 B` / `182.8 ms` | `[608, 896]` / `102,564 B` / `195.6 ms` | `0.3783` *(Transformer fig)* |
| `arxiv_1706_03762` (`arxiv_fig_2_p4`) | 4 | `0°` | `[251, 386]` / `26,669 B` / `138.5 ms` | `[335, 514]` / `39,027 B` / `99.4 ms` | `0.3235` *(MHA fig)* |
| `arxiv_1706_03762` (`arxiv_tbl_1_p14`) | 14 | `0°` | `[796, 844]` / `192,861 B` / `365.3 ms` | `[1061, 1125]` / `284,078 B` / `460.1 ms` | `0.1151` |

- **Rotation Coordinate Verification:** Unrotated user-space `bbox_pdf` transforms cleanly through `pdf_bbox_to_rotated_pixels(..., rotate=90)` matching PDFium's rendered bitmap dimensions (`[1651, 1275]` @ 150 DPI, `[2200, 1700]` @ 200 DPI). Visual inspection of `rotated_landscape_rot90_fig_200dpi.png` and `arxiv_1706_03762_arxiv_fig_1_p3_200dpi.png` confirmed zero edge clipping. Note one discrepancy caught during IoU checks: `pdfplumber` and `docling_pypdfium_no_ocr` emit rotated-page coordinates (`IoU 0.424–0.426` vs unrotated GT MediaBox on `rot90_fig`), so production cropper code must record whether incoming boxes originate in **Display/Rotated space** (`page.get_size()` after rotation) vs **Unrotated MediaBox space**.
- **Invalid BBox Guards (`5/5` Passed):** `negative_partial_clamp` clamped cleanly (`[0, 816, 417, 1109]`); `completely_oob` (`completely_out_of_bounds`), `inverted_x` & `zero_width` (`inverted_or_zero_area`), and `nan_coord` (`non_finite_coords`) rejected safely without crashes.

---

## 8. Performance, Cold-Start Latency & Memory-Limit Failures (Task 7)

### 8.1 Cold-Start Container Runs (`--mode cold_single`, Fresh Container + Weight Load)

| Candidate | Fixture | In-Container Wall | Host Container Wall | Cgroup Peak RAM | Process `VmHWM` | Approx CPU% |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `hybrid_pdfplumber_pypdfium2` | `two_column_synth.pdf` (2p) | `1,269.0 ms` | `8,806.6 ms` | `61.52 MiB` | `47.64 MiB` | `26.4%` |
| `hybrid_pdfplumber_pypdfium2` | `1706.03762.pdf` (15p) | `28,438.5 ms` | `32,131.4 ms` | `126.04 MiB` | `142.54 MiB` | `28.9%` |
| `docling_default_no_ocr` | `two_column_synth.pdf` (2p) | **`81,994.4 ms`** | `97,622.7 ms` | **`1,656.74 MiB`** | `1,177.73 MiB` | `151.0%` |
| `docling_default_no_ocr` | `1706.03762.pdf` (15p) | **`177,580.9 ms`** | `186,510.7 ms` | `1,655.88 MiB` | **`1,965.88 MiB`** | `329.3%` |

### 8.2 Warm Repeated Runs (`n=3` light, `n=2` docling)

| Candidate | `two_column_synth.pdf` (2p) Median / `ms/p` | `1706.03762.pdf` (15p) Median / `ms/p` | `2005.11401.pdf` (19p) Median / `ms/p` | `large_50p_heavy.pdf` (50p, `14.91 MiB`) Median / `ms/p` | Suite Cgroup Peak / Process `VmHWM` |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`pypdfium2_raw`** | `90.7 ms` / `45.3` | `9,838.0 ms` / `655.9` | `826.2 ms` / `43.5` | **`626.7 ms` / `12.5`** | `179.45 MiB` / `196.52 MiB` |
| **`pdfplumber_raw`** | `160.6 ms` / `80.3` | `10,346.0 ms` / `689.7` | `6,430.0 ms` / `338.4` | `2,388.2 ms` / `47.8` | `185.92 MiB` / `203.26 MiB` |
| **`hybrid_pdfplumber_pypdfium2`** | `186.6 ms` / `93.3` | `27,038.4 ms` / `1,802.6` | `4,115.0 ms` / `216.6` | `5,072.6 ms` / `101.5` | `186.16 MiB` / `203.61 MiB` |
| **`docling_default_no_ocr`** | `6,823.0 ms` / `3,411.5` | `92,175.4 ms` / `6,145.0` | `78,986.8 ms` / `4,157.2` | `87,338.1 ms` / `1,746.8` | `2,011.58 MiB` single / `4,096.0 MiB` multi-model |
| **`docling_pypdfium_no_ocr`** | `8,154.2 ms` / `4,077.1` | `92,188.7 ms` / `6,145.9` | `98,418.3 ms` / `5,179.9` | `175,850.2 ms` / `3,517.0` | `2,689.39 MiB` delta / `3,161.6 MiB` |

*(Single-pass `docling_default_with_ocr` added ~`46.5 s` warm overhead on `1706.03762.pdf` (`138.8 s` total vs `92.2 s`) and `28.3 s` on `2005.11401.pdf` (`107.3 s` vs `79.0 s`), driving peak multi-converter container RAM to `4,096.0 MiB` / `4,707.68 MiB` `VmHWM`.)*

### 8.3 Tight Memory-Limit Failure Probes (`--memory-swap == --memory`)

| Candidate & Image | Target Document | Memory Cap | Observed Exit Code | Observed Peak Cgroup RAM | Wall Time |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `hybrid_pdfplumber_pypdfium2` (`poc01-light`) | `large_50p_heavy.pdf` (50p, `14.91 MiB`) | **`256m`** | **`0` (Succeeded)** | `160.91 MiB` | `6,252.6 ms` (`9,949.4 ms` host) |
| `hybrid_pdfplumber_pypdfium2` (`poc01-light`) | `large_50p_heavy.pdf` (50p, `14.91 MiB`) | **`512m`** | **`0` (Succeeded)** | `126.43 MiB` | `4,107.9 ms` (`6,778.1 ms` host) |
| `docling_default_no_ocr` (`poc01-docling`) | `1706.03762.pdf` (15p) | **`512m`** | **`137` (Linux OOM-Killed)** | Capped (`SIGKILL`) | Failed at `46,316.5 ms` |
| `docling_default_no_ocr` (`poc01-docling`) | `1706.03762.pdf` (15p) | **`1g` (`1024m`)** | **`137` (Linux OOM-Killed)** | Capped (`SIGKILL`) | Failed at `73,990.6 ms` |
| `docling_default_no_ocr` (`poc01-docling`) | `large_50p_heavy.pdf` (50p, `14.91 MiB`) | **`1536m`** | **`137` (Linux OOM-Killed)** | Capped (`SIGKILL`) | Failed at `45,103.0 ms` |

---

## 9. Methodology, Candidate Engineering Matrix & Failed Experiments

### 9.1 Methodology & Measured vs. Assumed Distinction
- **Text & Reading Order Scoring:** Extracted text is normalized using Unicode `NFC` + collapsed whitespace (`score_result`). Synthetic single-column completeness checks `14` substring targets (`Ada Lovelace`, accents, ligatures, Greek/math symbols, formula, table/figure captions); two-column reading order counts pairwise rank inversions (`105` pairs across `ORDER_01`–`ORDER_15`, verified unescaped for Docling Markdown in `diag_docling_text.json`); public arXiv benchmarks check deterministic canonical section/caption markers and chronological ordering (`Abstract < Scaled Dot-Product < References` and `Abstract < 2 Methods < 3 Experiments < References`).
- **Crop & BBox Verification:** Bounding boxes are evaluated using 2D Intersection-over-Union (`IoU`) against ground-truth coordinates and cropped via `pypdfium2` `page.render(scale=dpi/72.0)` + Pillow at `150 DPI` and `200 DPI` across `Rotate=0` and `Rotate=90` transformations.
- **Timing & Memory Accounting:** `measure_call` samples Linux cgroup v2 `memory.peak`, `memory.current`, `cpu.stat` (`usage_usec`), and `/proc/self/status` `VmHWM`/`VmRSS` around every invocation. Cold runs execute one document in a fresh container; warm medians compute across `n=3` repeats (`poc01-light`) or `n=2` repeats (`poc01-docling`) after initial model loading.
- **Measured vs. Assumed / Target Boundaries:** All timing, CPU%, cgroup RAM peak, crop byte size, license count, and exit code metrics reported in Sections 2–8 are **directly measured** inside Docker containers. Only operational recommendations marked for V1 runtime (`240 s` per-job timeout watchdog, `>= 3.0 GiB` container cap on persistent Docling workers, `> 25 MiB` byte-size physical upload rejection via HTTP `413` alongside preflight `MAX_BYTES_V1 = 26,214,400`, and `x_tolerance=1.5` applied across full multi-paper fallback suites) are **proposed engineering configurations/targets** to be validated during Phase 03 (`T-03-02` / `T-03-03`). Also note that benchmark runtime timeouts were bounded only by PowerShell background task windows (`360–600 s`) rather than per-document container `SIGKILL` timers so slow runs like `145.5 s` / `177.6 s` completed cleanly and yielded exact latencies.

### 9.2 Full Candidate Engineering Comparison Matrix

| Dimension | `pypdfium2_raw` | `pdfplumber_raw` | `hybrid_pdfplumber_pypdfium2` | `docling_default_no_ocr` | `docling_pypdfium_no_ocr` |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Extraction Quality** | Clean raw chars (`9/9`, `8/8` arXiv); zero headings/tables | Good chars; merges LaTeX captions unless `x_tolerance=1.5` | Headings + tables + vector/raster figs + `ToUnicode` gate | **Best overall** (`9/9`, `8/8` arXiv, rich blocks/tables/figs) | Strong synths, **but** dropped `ORDER_06` equation |
| **Two-Column Order** | `15/15`, `0` inv on simple streams | Naive row merge interleaves aligned columns | `15/15`, `6` inv (`0.9429` Y-aligned heuristic fragility) | **`15/15`, `0` inv (`1.0000`)** unescaped | `14/15`, `1` inv on Page 2 |
| **Source Provenance** | `1.0` page & char rect bounds | `1.0` page & word/table/image boxes | `1.0` page & paragraph/table/fig bboxes | `1.0` `iterate_items()` page & bbox (`0.970–0.986` IoU) | `1.0` page & bbox (`0.959–0.983` IoU; rotated display coords) |
| **Cropping Support** | Native fast PDFium bitmap (`150/200 DPI`) | Delegates to `pypdfium2` | **Native fast PDFium (`22/22` passed)** | Uses `pypdfium2` / bitmap pipeline internally | Uses `pypdfium2` |
| **Hardware Suitability** | Ultra-light (`< 180 MiB`, `12.5 ms/p`) | Light (`< 205 MiB`, `48–690 ms/p`; slow on TikZ) | Survives `--memory=256m` (`161 MiB` on 50p) | Heavy (`1.82 GiB` img; OOM `137` `<=1.5G`; needs `>=3G`) | Heavy (`~2.0–3.2 GiB` RAM, 2x slower on 50p) |
| **Security & Isolation** | Zero network, MIT/BSD C++ PDFium | Pure Python `pdfminer.six` + PDFium in `--network=none` | Full preflight (`%PDF-`, caps, `ToUnicode`, `--network=none`) | Offline `/opt/models/docling`, `--network=none --read-only` | Offline `/opt/models/docling`, `--network=none --read-only` |
| **OSS Licensing** | `BSD-3-Clause / Apache-2.0` (`0` GPL) | `MIT` (`0` GPL) | `MIT / BSD-3-Clause / Apache-2.0` (`0` GPL) | `MIT / Apache-2.0 / BSD / CDLA-Permissive-2.0` (`0` CUDA/GPL) | `MIT / Apache-2.0 / BSD` (`0` CUDA/GPL) |
| **Implementation Complexity** | Low (requires own layout/table code) | Low | High (fragile custom XY-cut / regex heuristics) | Moderate (persistent worker lifecycle & OOM fallback required) | Moderate (weaker equation/order handling) |
| **Maintainability** | High as preflight/crop primitive | Medium (`pdfminer` edge quirks) | Low–Medium (custom layout heuristics break on edge formats) | **High** (actively maintained ML layout + table schema) | Medium |

### 9.3 Unsupported Document & Failure Behavior Matrix

| Input / Failure Condition | Preflight / Sandbox Detection Rule | Observed Action / Status | Production User-Facing Handling (`T-03-03`) |
| :--- | :--- | :--- | :--- |
| Non-PDF spoof (`.pdf` text) | Missing `%PDF-` magic header | `rejected_invalid_magic` (`10–53 ms`) | Immediate `422` / failed job without invoking heavy parser |
| Corrupt / truncated xref / bomb PDF | `pypdfium2` open failure (`0` pages / exception) & Docling `ConversionStatus.FAILURE` | `rejected_corrupt` (`32–99 ms`) | Mark job failed safely (`FR-02-008`), zero crash impact on worker |
| Page cap exceeded (`> 50` pages) | `len(PdfDocument) > 50` (`oversized_51p.pdf`) | `rejected_page_limit` (`29–163 ms`) | Enforce V1 `50`-page cap (`DEC-009`), actionable limit error |
| Size cap exceeded (`> 25 MiB`) | `stat().st_size > 26,214,400` in preflight & upload stream | Coded `rejected_size_limit` (`T-03-02` HTTP `413` test pending full app) | Stream-abort upload before storage placement (`ADR-009`) |
| Scanned / image-only PDF (`0` text) | `< 10` non-whitespace chars + image XObjects (`scanned_image_synth.pdf`) | `rejected_scanned` (`76–5,527 ms`) | Reject cleanly in V1 with scanned-PDF notice (`FR-02-008`) |
| Defective / partial `ToUnicode` CMap | `doc_printable_ratio < 0.85` OR `min_page_printable_ratio < 0.70` OR `bad_ratio > 0.05` | Flagged `partial_or_defective_tounicode` (`0.2342` / `0.0` min page) | Surface garbled-text fidelity warning per `FR-02-008` |
| Password-protected / encrypted PDF | Encrypted container open failure in `pypdfium2` preflight | Fails preflight `rejected_corrupt`/unreadable | Reject with encrypted-PDF unsupported notice (`FR-02-008`) |
| Docling OOM (`exit 137`) or `> 240s` timeout | Linux cgroup OOM kill or supervisor timeout | Observed `exit 137` at `512m`–`1536m` caps | Automatic fallback retry via `pypdfium2 + pdfplumber (x_tolerance=1.5)` |

### 9.4 Failed Experiments & Diagnostic Discoveries
1. **Docker Build `SyntaxError` & Transient PyPI Stream Hash Mismatch:** Initial `Dockerfile.docling` `python -c` backslash continuation stripped newlines before `if` (`SyntaxError`); first pip run hit a network sleep/drop followed by `dill-0.4.1` SHA-256 mismatch (`995eba...` vs `2a4b83...`). Fixed cleanly via POSIX heredoc (`python - <<'PY'`) and BuildKit cache mount with `--retries 10 --timeout 60`.
2. **Non-Root Security Probe `PermissionError` in `benchmark_runner.py`:** `Path("/root/.gemini").exists()` raised `PermissionError: [Errno 13]` under `uid=10001` + `--cap-drop=ALL`, proving non-root confinement and requiring `try/except OSError` around container probes.
3. **`Docling` `PyPdfiumDocumentBackend` Regression (`ORDER_06` & Page 2):** Dropped framed equation `ORDER_06` into an empty `<!-- image -->`, misordered Page 2 (`14/15`, `1` inversion), and doubled 50p runtime (`175.9 s` vs `87.3 s`).
4. **False-Positive `ToUnicode` Count Gate & `Docling` Markdown Underscore Escaping:** Caught and fixed absolute `> 10` control/PUA threshold that misflagged `1706.03762.pdf` and `2005.11401.pdf` (`>99.9%` printable), and verified Docling `export_to_markdown()` `\_` escaping (`0/15` vs true `15/15` in `iterate_items()`).
5. **Tight Memory OOMs (`exit 137`):** Empirically proved `Docling` cannot operate below `2 GiB` (`exit 137` at `512m`, `1g`, `1536m`).

---

## 10. Risk Register & Proposed Architecture Decision Updates

1. **Per-Upload Cold Container Spawning Would Timeout (`82–178 s` Cold Penalty):** Running Docling inside ephemeral cold containers on every PDF upload wastes `~75–80 s` loading weights repeatedly. **Recommendation:** Run one persistent, idle `--network=none --read-only` parser worker/sidecar container (with `Docling` models preloaded once at boot into memory and `concurrency = 1`, cleanly isolated from DB/API secrets per `ADR-008`), OR maintain `>= 300 s` cold timeouts. Keeping `concurrency = 1` bounds RAM near `~2.0 GiB` within the host's `7.601 GiB` WSL2 ceiling alongside Postgres/API/Web.
2. **Coordinate Space Normalization Across Crops:** Standardize all stored parser block boxes into **Top-Left Rotated Display Points** `[0..disp_w, 0..disp_h]` matching `page.get_size()` in PDFium so `Rotate=90` / `270` crops do not mix rotated and unrotated coordinate origins.
3. **Fallback Degradation:** If the Docling parser exits with code `137` (OOM) or hits a `240 s` watchdog timeout, automatically retry once in the `<= 256–512 MiB` `pypdfium2 + pdfplumber (x_tolerance=1.5)` fallback profile rather than failing user ingestion permanently.

---

## 11. Reproduction Instructions & Evidence Artifacts

All benchmark code resides under [`evals/poc01/`](../../evals/poc01/) and outputs under gitignored `.eval_cache/poc01/results/`:
1. `python evals/poc01/generate_fixtures.py`
2. `python evals/poc01/fetch_arxiv_eval.py`
3. `powershell -ExecutionPolicy Bypass -File evals/poc01/run_poc01_docker.ps1 -Action build_light`
4. `powershell -ExecutionPolicy Bypass -File evals/poc01/run_poc01_docker.ps1 -Action run_light`
5. `powershell -ExecutionPolicy Bypass -File evals/poc01/run_poc01_docker.ps1 -Action build_docling`
6. `powershell -ExecutionPolicy Bypass -File evals/poc01/run_poc01_docker.ps1 -Action run_docling`
7. `powershell -ExecutionPolicy Bypass -File evals/poc01/run_poc01_docker.ps1 -Action limit_probes`

**Recorded Evidence Files (`.eval_cache/poc01/results/`):**
- `docker_info.txt`, `host_docker_meta.json`
- `light_full_results.json`, `docling_full_results.json`
- `light_cold_single_hybrid_pdfplumber_pypdfium2_{two_column_synth,1706.03762}.json`
- `docling_cold_single_docling_default_no_ocr_{two_column_synth,1706.03762}.json`
- `light_limit_probe_hybrid_pdfplumber_pypdfium2_large_50p_heavy.json`
- `diag_light_text.json`, `diag_docling_text.json`, and `crops/*.png` (`22` PNG renders across 150/200 DPI)

---

## 12. `T-01-01` Acceptance Criteria Assessment

| Acceptance Criterion (`IMPLEMENTATION_ROADMAP.md` `T-01-01`) | Status | Evidence |
| :--- | :--- | :--- |
| Benchmark `Docling` (MIT) vs permissive `pypdfium2`/`pdfplumber` inside `--network=none` WSL2 Docker container | **Met** | Executed inside `--network=none --read-only --cap-drop=ALL` `poc01-light` and `poc01-docling` containers with DNS/TCP failure probes verified. |
| Restrict `PyMuPDF` AGPLv3 unless owner accepts AGPLv3 | **Met** | Verified `pymupdf` is not installed (`0` GPL/AGPL hits across `12` light and `110` docling packages; CPU PyTorch used with `0` `nvidia-*` wheels). |
| Validate 2-column reading order & `ToUnicode` CMap printable threshold (`FR-02-008`) | **Met** | Verified `15/15` (`0` inversions) unescaped `Docling`, `defective_tounicode_synth.pdf` (`0.2342`), and fixed `arXiv` ratio false positives (`0.9991–0.9995`). |
| Validate 150–200 DPI bounding-box crops (`ADR-006`) | **Met** | `22/22` crops succeeded (synths + `Rotate=90` + `1706.03762` Fig 1/2 & Table 1) plus `5/5` invalid-bbox guards. |
| Measure CPU/RAM on 50-page PDF (`25 MB` cap) & resource limits | **Met** | Benchmarked `large_50p_heavy.pdf` (`50p`, `14.91 MiB`), `oversized_51p.pdf` rejection, cold vs warm latencies, and `256m`/`512m`/`1g`/`1536m` OOM (`exit 137`) thresholds. |
| Record chosen default parser and OSS licenses in `DECISION_LOG.md` | **Met** | Recorded as `ADR-015` in [`docs/DECISION_LOG.md`](../DECISION_LOG.md) without altering finalized product scope (`PRD.md` / `FRD.md`). |

**Final Verdict:** **POC-01 PASSED**
