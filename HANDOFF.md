# Project Handoff & State Snapshot

> **Generated:** `2026-11-21 17:30:16 UTC`  
> **Mode:** `Active Checkpoint & Audit Handoff`  
> **Environment:** `Darwin (arm64)` | Python: `3.9.6`

---

## 1. Quick Resume Commands (For New Machine or Session)

To immediately resume, verify, or re-run this research pipeline on another computer:

```bash
# 1. Setup directories, script permissions, and instruction symlinks
make setup

# 2. Run pre-flight environment diagnostic
make doctor

# 3. Run analysis (choose your engine)
make estimate     # Stata pipeline
make estimate-r   # R pipeline
make estimate-py SCRIPT=src/python/example_model.py # Python pipeline

# 4. Generate high-resolution publication figures
make figures

# 5. Run deterministic verification & generate executive deliverables
make verify       # Enforce zero-hallucination audit gate
make publish      # Compile branded Word deliverable (.docx)
make publish-pdf  # Compile executive PDF deliverable (.pdf)
make slides       # Compile PowerPoint presentation (.pptx)
```

---

## 2. System & Dependency Environment

| Component | Status / Path | Purpose |
| :--- | :--- | :--- |
| **Python Runtime** | `/Library/Developer/CommandLineTools/usr/bin/python3 (Python 3.9.6)` | Core orchestration & audit gate |
| **Stata Engine** | `/usr/local/bin/stata-mp (stata-mp:  usage:  stata-mp [-h -q -s -b] ["stata command"])` | Econometric estimation |
| **R Engine** | `/opt/homebrew/bin/Rscript (Rscript (R) version 4.6.2 (2026-10-29))` | Statistical estimation & data prep |
| **Pandoc CLI** | `/opt/homebrew/bin/pandoc (pandoc 3.14)` | Word & PowerPoint deliverable generation |
| **WeasyPrint** | `/opt/homebrew/bin/weasyprint (WeasyPrint version 70.0)` | Direct executive PDF compilation |
| **Zotero Integration** | `Local Zotero App (Permission Restricted in Sandbox)` | Offline / local literature synchronization |
| **Git Version Control** | `— @ — (—)` | Provenance tracking |

---

## 3. Cryptographic Checksum Registry (SHA-256 Audit Trail)

Every data file, metric registry, and compiled deliverable is tracked with cryptographic hashes to prevent tampering or silent data drift:

| Artifact Path | Description | SHA-256 Digest | Status |
| :--- | :--- | :--- | :--- |
| `data/processed/panel_clean.dta` | Cleaned Empirical Panel Dataset (Stata binary) | `27689adfa8c3...` | Present |
| `data/processed/panel_clean.csv` | Cleaned Empirical Panel Dataset (Universal CSV) | `c17e7f4c868f...` | Present |
| `outputs/metrics/ground_truth.json` | Single Source of Truth Metric Registry | `10b7a56adfe9...` | Present |
| `outputs/metrics/stata_raw_metrics.csv` | Stata Batch Empirical Metric Export | `7e9227ad7ba7...` | Present |
| `outputs/metrics/r_raw_metrics.csv` | R Batch Empirical Metric Export | `6e0689374d52...` | Present |
| `outputs/reports/draft_report.md` | Draft Findings Memo (Parameterized Tags) | `9c0eef52ad38...` | Present |
| `outputs/reports/FINAL_VERIFIED.md` | Verified Publication Report (Zero Hallucination) | `ab0e569b2de4...` | Present |
| `outputs/reports/Client_Deliverable.pdf` | Executive PDF Deliverable (WeasyPrint) | `db3abc58eb17...` | Present |
| `outputs/reports/Client_Deliverable.docx` | Executive Word Deliverable (Pandoc Reference) | `01b221103fa8...` | Present |
| `outputs/reports/Client_Slides.pptx` | Executive Presentation Deck (Pandoc PPTX) | `397fbbda42c3...` | Present |
| `config/zotero_collections.json` | Zotero Literature Registry & Metadata Index | `4625aa312c16...` | Present |
| `config/literature_search_results.json` | Topic Literature Search Results (OpenAlex) | `f57bbcd72c75...` | Present |
| `outputs/references.bib` | Project BibTeX Bibliography File | `ba07c7f51b69...` | Present |

---

## 4. Empirical Ground-Truth Metrics Registry

The active values registered in `outputs/metrics/ground_truth.json`:

| Metric Identifier | Value | Type | Decimals | Provenance Source | Last Synchronized (UTC) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `mean_log_wage` | **1.67** | `float` | `4` | `example_model.py:L16` | `2026-11-20T20:17:44Z` |
| `sample_size_total` | **19,010** | `int` | `0` | `02_estimations.do:L17` | `2026-11-21T17:25:19Z` |
| `union_premium_coef` | **0.1005** | `float` | `4` | `02_estimations.do:L19` | `2026-11-21T17:25:19Z` |
| `union_premium_pvalue` | **8.00e-25 (< 0.001)** | `float` | `4` | `02_estimations.do:L21` | `2026-11-21T17:25:19Z` |
| `union_premium_se` | **0.0097** | `float` | `4` | `02_estimations.do:L20` | `2026-11-21T17:25:19Z` |
| `unique_individuals` | **4,134** | `int` | `0` | `02_estimations.do:L18` | `2026-11-21T17:25:19Z` |

---

## 5. Verification & Audit History

- **Latest Audit Certificate:** [`audit_2026-11-21_172519.json`](file:///Users/james/Library/CloudStorage/GoogleDrive-j4clear@gmail.com/My Drive/0001_ai_product/agentic-research-kit/logs/validation/audit_2026-11-21_172519.json)
  - Gate Status: **PASSED**
  - Metrics Verified: `0`
  - Untagged Orphan Numbers: `0`
  - Timestamp: `2026-11-21T17:25:19Z`
- **Recent Execution Logs:**
  - [`2026-11-21_172518_00_master.log`](file:///Users/james/Library/CloudStorage/GoogleDrive-j4clear@gmail.com/My Drive/0001_ai_product/agentic-research-kit/logs/runs/2026-11-21_172518_00_master.log)
  - [`2026-11-21_172505_00_master.log`](file:///Users/james/Library/CloudStorage/GoogleDrive-j4clear@gmail.com/My Drive/0001_ai_product/agentic-research-kit/logs/runs/2026-11-21_172505_00_master.log)
  - [`2026-11-21_172323_03_figures.log`](file:///Users/james/Library/CloudStorage/GoogleDrive-j4clear@gmail.com/My Drive/0001_ai_product/agentic-research-kit/logs/runs/2026-11-21_172323_03_figures.log)
  - [`2026-11-21_172024_03_figures.log`](file:///Users/james/Library/CloudStorage/GoogleDrive-j4clear@gmail.com/My Drive/0001_ai_product/agentic-research-kit/logs/runs/2026-11-21_172024_03_figures.log)
  - [`2026-11-20_201748_00_master.log`](file:///Users/james/Library/CloudStorage/GoogleDrive-j4clear@gmail.com/My Drive/0001_ai_product/agentic-research-kit/logs/runs/2026-11-20_201748_00_master.log)

---

## 6. Prime Directive & Governance Reminder

1. **Never Cite Without Reconciliation**: All numbers in report prose MUST use `{{formatted_value|metric_key}}` syntax matching `ground_truth.json`.
2. **Immutable Raw Data**: Never modify files in `data/raw/`.
3. **Zero Orphan Numbers**: Any numeric claim not tagged with an approved key is rejected at the audit gate with exit code 1.
4. **Full Provenance**: Code snapshots are archived in `logs/runs/` with every execution run.
