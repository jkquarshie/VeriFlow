# VeriFlow


<img width="1094" height="345" alt="Screenshot 2026-11-24 at 14 23 17" src="https://github.com/user-attachments/assets/fc58dc2a-c95a-4d29-9147-0a35ba751bbc" />



**VeriFlow** is an audit-proof empirical research and automated reporting pipeline designed for researchers, analysts, data scientists, economists, and policy professionals. 


VeriFlow eliminates empirical hallucinations by bridging statistical and analytical tools (**Python**, **R**, **Stata**, and **EViews**) directly to AI-assisted literature collection, descriptive and causal data analysis, automated figure drafting, cryptographic verification, and multi-format publication (**PDF**, **Word**, **PowerPoint**).

---

## Why VeriFlow?

<img width="1123" height="496" alt="Screenshot 2026-11-24 at 14 25 51" src="https://github.com/user-attachments/assets/93dba42f-393c-4212-92f8-5f4f53547c8b" />



When using Large Language Models (LLMs) or coding agents (Claude Code, OpenCode, Gemini CLI, Cursor) for empirical research, agents can easily misquote regression coefficients, wrongly cite citations, or run analyses without reproducible code snapshots.

VeriFlow solves this by establishing **strict computational guardrails**:

1. **Zero Hallucinated Numbers**: Claims drafted in reports are mathematically reconciled against `outputs/metrics/ground_truth.json`.
2. **Immutable Raw Data**: Raw datasets stored in `data/raw/` are strictly read-only.
3. **Reproducible Snapshots**: Every estimation run automatically snapshots execution code, logs, and outputs in `logs/runs/`.
4. **Engine Agnostic**: Works out of the box with whatever analytical tool you or your team already uses (Stata, R, Python, EViews).
5. **Zero-Friction CLI**: Run the entire lifecycle via the secure `./vf` wrapper or standard `make`.

---

## Quick Start Guide

### 1. Clone & Set Up Your Workspace
You can clone VeriFlow directly as your new research project workspace:

```bash
# Clone repository
git clone https://github.com/jkquarshie/VeriFlow.git my-research-project
cd my-research-project

# Install core Python dependencies (Python >= 3.8)
make install

# Optional: Install enhanced export packages (PDF WeasyPrint, openpyxl, pyarrow)
make install-optional
```

### 2. Pre-Flight Diagnostic (`vf doctor`)
Run the pre-flight check to inspect your system binaries, packages, and environment:

```bash
./vf doctor
# or: make doctor
```

The doctor automatically discovers which tools are installed on your system (Stata MP/SE, Rscript, Python, Pandoc, WeasyPrint) and writes an `.engine` sentinel file for seamless auto-selection.

---

## Working with AI Agents (Claude Code, OpenCode, Gemini CLI)

VeriFlow is built natively for agentic workflows. All operating protocols and guardrails are defined in a single file: [`AGENTS.md`](AGENTS.md).

### The Recommended Agent Workflow

```
       ┌────────────────┐
       │   vf doctor    │  ◄── Diagnostic: detects installed software & environment
       └───────┬────────┘
               ▼
       ┌────────────────┐
       │ vf lit-search  │  ◄── Literature: OpenAlex auto-fetch + Zotero local sync
       └───────┬────────┘
               ▼
       ┌────────────────┐
       │  vf estimate   │  ◄── Auto-routes to Stata / R / Python batch pipelines
       └───────┬────────┘
               ▼
       ┌────────────────┐
       │   vf figures   │  ◄── Publication-ready plots (PNG + SVG vector graphics)
       └───────┬────────┘
               ▼
       ┌────────────────┐
       │   vf verify    │  ◄── Audit Gate: validates draft claims against ground truth
       └───────┬────────┘
               ▼
       ┌────────────────┐
       │   vf publish   │  ◄── Generates Client_Deliverable.docx, .pdf, & .pptx
       └────────────────┘
```

#### Step 1: Initialize Your Agent
Open your AI agent inside your project directory and paste:
> *"Read `AGENTS.md` and `HANDOFF.md`. Run `vf doctor` to verify our environment, then ask me about my research objectives so we can configure the project."*

#### Step 2: Plug in Your Data & Specifications
VeriFlow adapts completely to your empirical methodology:
* **Your Data (`data/raw/` & `data/processed/`):**
  Add your raw survey or administrative files (`.csv`, `.dta`, `.xlsx`, `.parquet`) into `data/raw/`. Your agent authors cleaning routines in your chosen language:
  * **Stata**: `src/stata/01_clean_merge.do`
  * **R**: `src/r/01_clean_merge.R`
  * **Python**: `src/python/data_cleaning.py`
* **Your Schema (`config/project_schema.yaml`):**
  Specify panel ID variables, project title, and numerical tolerance settings.
* **Your Analysis & Metrics:**
  Whether computing summary statistics, crosstabs, A/B testing, survey weights, or complex econometric models (Fixed Effects, IV, DID), your scripts log key estimates and metrics into `outputs/metrics/ground_truth.json`.
* **Your Literature:**
  Auto-search and fetch Open Access papers and BibTeX citations:
  ```bash
  ./vf lit-search QUERY="renewable energy subsidies industrial output" LIMIT=5 DOWNLOAD=1
  ```
  Or sync seamlessly from your local desktop Zotero library:
  ```bash
  ./vf sync-zotero
  ```

#### Step 3: Verified Drafting & Publishing
1. Your agent drafts the report in `outputs/reports/draft_report.md` using metric tags (e.g. `{{0.155|b_ols}}`).
2. Run the audit gate:
   ```bash
   ./vf verify
   ```
   If any number does not match `ground_truth.json`, the audit gate halts with exit code `1` and shows the exact line mismatch.
3. Once verified, compile publication-grade outputs:
   ```bash
   ./vf publish        # Compiles branded Word (.docx)
   ./vf publish-pdf    # Compiles publication PDF (.pdf)
   ./vf slides         # Compiles PowerPoint presentation (.pptx)
   ```

---

## Engine Auto-Selection & Manual Overrides

VeriFlow automatically detects your analytical software so you never have to remember custom commands:

| Preference Order | Detection Rule | Target Invoked by `vf estimate` |
|---|---|---|
| **1️⃣ Stata** | `stata-mp`, `stata-se`, `stata` on PATH or `/Applications/Stata/` | `make estimate-stata` |
| **2️⃣ R** | `Rscript` on PATH, `/opt/homebrew/bin/Rscript`, or `/usr/bin/` | `make estimate-r` |
| **3️⃣ Python** | Default fallback | `make estimate-py` |
| **4️⃣ EViews** | Compatibility guidance bridge | `make estimate-eviews` |

### Manual Engine Invocations
You can always target a specific engine explicitly:
```bash
./vf estimate-stata                          # Run Stata do-files
./vf estimate-r                              # Run R pipeline
./vf estimate-py SCRIPT=src/python/model.py  # Run custom Python script
./vf estimate-eviews                         # Display EViews bridge guidance
```

---

## Comprehensive Command Reference

All commands can be invoked either via `./vf <command>` or `make <command>`:

| Command | Category | Purpose |
|---|---|---|
| `vf doctor` | Diagnostics | Pre-flight check: verifies binaries, packages, and environment |
| `vf test` | Testing | Runs automated unit tests across doctor, bridges, and plots |
| `vf setup` | Setup | Initializes directories, permissions, and templates |
| `vf install` | Dependencies | Installs core Python packages from `requirements.txt` |
| `vf install-optional` | Dependencies | Installs optional PDF/Excel/Parquet enhancements |
| `vf install-R-deps` | Dependencies | Installs R packages from `requirements-R.txt` |
| `vf sync-zotero` | Literature | Syncs references and BibTeX from local Zotero desktop or cloud API |
| `vf lit-search` | Literature | Queries OpenAlex for academic papers and downloads OA PDFs |
| `vf estimate` | Analysis | Auto-selects engine and runs master estimation pipeline |
| `vf figures` | Visuals | Exports modern publication charts (both PNG & SVG vector) |
| `vf verify` | Verification | Reconciles report numbers against ground truth; writes `FINAL_VERIFIED.md` |
| `vf publish` | Deliverables | Compiles verified report to Microsoft Word (`Client_Deliverable.docx`) |
| `vf publish-pdf` | Deliverables | Compiles verified report to executive PDF (`Client_Deliverable.pdf`) |
| `vf slides` | Deliverables | Compiles verified report into PowerPoint slides (`Client_Slides.pptx`) |
| `vf handoff` | Continuity | Records state checksums and updates `HANDOFF.md` between sessions |

---

## Repository Layout

```text
VeriFlow/
├── AGENTS.md                 # Master agent governance & anti-hallucination protocols
├── Makefile                  # Build definitions and recipe targets
├── vf                        # Hardened command-line wrapper
├── requirements.txt          # Core dependencies (pandas, numpy, matplotlib)
├── requirements-optional.txt # Optional enhancements (weasyprint, openpyxl, pyarrow)
├── requirements-lock.txt     # Pinned dependency freeze
├── config/
│   ├── fig_style.cfg         # Matplotlib publication rc style configuration
│   ├── project_schema.yaml   # Project metadata, ID variables, & tolerance rules
│   ├── pdf_style.css         # Styling stylesheet for executive PDF exports
│   └── reference.docx        # Word deliverable styling template
├── data/
│   ├── raw/                  # Immutable original datasets (read-only)
│   ├── interim/              # Temporary staging files
│   ├── processed/            # Cleaned, analysis-ready datasets
│   └── literature/           # Downloaded PDF academic papers
├── outputs/
│   ├── metrics/              # ground_truth.json and regression outputs
│   ├── figures/              # Generated high-res PNG & SVG vector plots
│   ├── tables/               # Formatted markdown & LaTeX tables
│   ├── references.bib        # BibTeX citations
│   └── reports/              # Draft reports, slides, and final deliverables
├── src/
│   ├── python/               # doctor.py, plot_results.py, bridge scripts
│   ├── r/                    # R analysis pipelines (00_master.R, 01_clean.R)
│   ├── stata/                # Stata batch do-files (00_master.do, 03_figures.do)
│   └── agents/               # Modular prompt templates and tool definitions
└── tests/                    # Automated unit test suite
```

---

## Security & Privacy

* **Zero Plaintext Secrets**: Real API tokens are never committed. Templates live in `.env.example`, while `.env` and `.zotero` are protected by `.gitignore`.
* **Path Masking**: Local database paths and sensitive directories are masked (`[REDACTED]`) in diagnostic logs.
* **Command Whitelisting**: The `./vf` wrapper rejects unauthorized commands or shell chaining to prevent script injection.
* **Rigorous Verification**: Output certificates with SHA-256 hashes are generated in `logs/validation/` on every verification run.

---

## Contributing

Contributions are welcome! Please follow these guidelines:
1. Ensure `vf test` and `vf doctor` pass cleanly before submitting changes.
2. Maintain compatibility with Stata, R, and Python workflows.
3. Open a feature branch and submit a pull request.

---

## License

MIT License. See [LICENSE](LICENSE) for details.
