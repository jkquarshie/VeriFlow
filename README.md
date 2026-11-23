# VeriFlow

**VeriFlow** (formerly *Agentic Research Kit*) is a reproducible, end‑to‑end research pipeline for quantitative social‑science projects. It automates literature collection, data cleaning, model estimation, figure generation, report validation, and final publishing – all from a single command‑line interface.

---

## 📦 Quick Start (All Users)

```bash
# Clone the repository (or clone directly as your custom project directory)
git clone https://github.com/jkquarshie/VeriFlow.git my-research-project
cd my-research-project

# Install core Python dependencies (requires Python ≥3.8)
make install

# Verify the environment – doctor detects available engines (Stata, R, Python)
make doctor
```

If the `doctor` finishes with **✅ Environment check complete**, your environment is verified and ready.

---

## 🤖 Working With Your AI Agent (Claude Code, OpenCode, Gemini CLI)

VeriFlow is designed from the ground up for agentic development. Pre-configured agent governance protocols reside in `AGENTS.md` and `CLAUDE.md`.

### 1. Starting a New Project with Your Agent
1. Open your agent in your cloned directory (e.g. `claude` or `opencode`).
2. Give the agent its startup prompt:
   > *"Read `AGENTS.md` and `HANDOFF.md`. Run `vf doctor` to verify our setup, then ask me about my research objectives so we can configure the project."*
3. The agent verifies the environment, checks your available engines, and asks for your research questions, datasets, and methods.

### 2. How VeriFlow Adapts to Your Custom Project
VeriFlow provides the verification and pipeline architecture, while your specific project supplies the content:

* **Your Data (`data/raw/` & `data/processed/`):**
  Place your raw datasets (`.dta`, `.csv`, `.xlsx`, `.parquet`) into `data/raw/`. The raw directory is strictly immutable. Your agent writes your data cleaning and merging pipelines using the tool you prefer:
  * **Stata**: `src/stata/01_clean_merge.do`
  * **R**: `src/r/01_clean_merge.R`
  * **Python**: `src/python/data_cleaning.py`
  The cleaning script saves the reproducible, analysis-ready dataset directly into `data/processed/`.
* **Your Schema (`config/project_schema.yaml`):**
  Define your project title, unit-of-analysis identifiers (e.g., `firm_id`, `year`), and numeric verification thresholds.
* **Your Methodology (`src/stata/`, `src/r/`, `src/python/`):**
  Whether estimating Difference-in-Differences, Panel IV, or Machine Learning models, your agent creates scripts that log model outputs to `outputs/metrics/ground_truth.json`.
* **Your Literature:**
  Sync your local desktop Zotero library (`vf sync-zotero`) or auto-search OpenAlex (`vf lit-search QUERY="your topic"`) to automatically collect BibTeX keys and PDFs.
* **Anti-Hallucination Report Verification:**
  When drafting (`outputs/reports/draft_report.md`), the agent tags claims with metric keys (`{{0.155|b_ols}}`). Running `vf verify` cross-checks claims against `ground_truth.json`, preventing empirical hallucinations and generating an audit certificate in `logs/validation/`.

---

## 🛠️ Engine Auto‑Selection

VeriFlow can run the estimation step with **Stata**, **R**, **Python**, or (future) **EViews**. The `doctor` script writes a hidden file `.engine` containing the preferred engine based on what is installed on the host machine:

| Preference order | Detects a binary → writes this value to `.engine` |
|------------------|-----------------------------------------------|
| 1️⃣ Stata        | `stata` |
| 2️⃣ R            | `r` |
| 3️⃣ Python       | `python` |
| 4️⃣ EViews (not yet implemented) | `eviews` |

The generic command

```bash
make estimate   # or ./vf estimate
```
automatically dispatches to the appropriate engine‑specific target (`estimate‑stata`, `estimate‑r`, `estimate‑py`).  Power‑users can still call the explicit targets if they need to override the auto‑selection.

---

## 🧪 Setting Up Specific Engines

### 1️⃣ Stata (Windows/macOS/Linux)

* Ensure the Stata binary is on your `PATH` or set the environment variable `STATA_BIN` to the full path.
* Common names that `doctor` checks:
  * `stata-mp`
  * `stata-se`
  * `stata`
  * macOS bundle paths such as `/Applications/Stata/StataMP.app/Contents/MacOS/stata-mp`
* After confirming with `make doctor`, run:

```bash
make estimate   # auto‑selects Stata because it is the highest‑priority engine present
```

### 2️⃣ R (Windows/macOS/Linux)

* Install R (>= 4.0) and make sure `Rscript` is reachable.
* macOS shortcut: `brew install --cask r`
* Linux: `sudo apt-get install -y r-base`
* Windows: download from <https://cran.r-project.org/bin/windows/base/>
* If Stata is not found but R is, `make estimate` will invoke the R pipeline (`estimate‑r`).

### 3️⃣ Python (Default)

* The core Python environment is managed via `requirements.txt`.
* Install with:

```bash
make install            # core dependencies
make install-optional   # optional PDFs, Excel, etc.
```
* If neither Stata nor R are present, the pipeline falls back to the Python estimation script (`example_model.py`).

### 4️⃣ EViews (Planned)

* An EViews bridge is not yet implemented. The placeholder target `estimate‑eviews` will simply print a friendly message.  Feel free to contribute an implementation!

---

## 📊 Running the Full Pipeline

```bash
# 1. Verify environment
make doctor

# 2. Estimate (auto‑selects engine)
make estimate

# 3. Generate figures (Python + Stata)
make figures

# 4. Validate the report against the ground‑truth metrics
make verify

# 5. Compile slides (requires Pandoc)
make slides

# 6. Publish final deliverables (Word & PDF)
make publish       # Word
make publish-pdf   # PDF
```

All steps write timestamped entries to `.ag_handlog` so you can reconstruct the exact workflow later.

---

## 🧪 Test Suite

A minimal test harness lives under the `test/` directory. It runs the most common commands in a temporary sandbox to ensure the repository works on a fresh machine.

```bash
cd test
./run_all.sh
```

The script will:
1. Run `make doctor` and check that a `.engine` file is created.
2. Execute `make estimate` (auto‑selection) and verify that the ground‑truth JSON is populated.
3. Generate figures and ensure the expected PNG/SVG files exist.

---

## 📁 Repository Layout

```
VeriFlow/
├─ .ag_handlog            # Runtime hand‑off log (auto‑generated)
├─ .engine                # Auto‑selection sentinel (generated by doctor)
├─ Makefile               # Core build targets
├─ README.md              # YOU ARE HERE
├─ config/                # style files, Zotero placeholders, etc.
├─ data/                  # raw / interim / processed
├─ outputs/               # metrics, figures, reports
├─ src/python/            # doctor, bridges, analysis scripts
├─ src/r/                 # R master script (00_master.R)
├─ src/stata/             # Stata master do‑files
├─ vf                     # Bash wrapper exposing `vf <cmd>`
├─ test/                  # Minimal integration test harness
└─ ...
```

---

## 🤝 Contributing

* Fork the repo and create a feature branch.
* Keep `make doctor` passing and add any new binaries to the detection list in `src/python/doctor.py`.
* Update the README if you add a new engine or workflow step.
* Pull requests are welcome!

---

## 📜 License

MIT – see the `LICENSE` file.
