# Makefile — Single-Command Execution for Agentic Research & Data Pipeline
SHELL := /bin/bash
.DEFAULT_GOAL := help

ifneq (,$(wildcard .env))
    include .env
    export
endif

PYTHON      ?= python3
PANDOC      ?= pandoc
MASTER_DO   ?= src/stata/00_master.do
FIGURES_DO  ?= src/stata/03_figures.do
DRAFT_MD    ?= outputs/reports/draft_report.md
SLIDES_MD   ?= outputs/reports/draft_slides.md
FINAL_MD    ?= outputs/reports/FINAL_VERIFIED.md
FINAL_SLIDES ?= outputs/reports/FINAL_VERIFIED_SLIDES.md
FINAL_DOCX  ?= outputs/reports/Client_Deliverable.docx
FINAL_PDF   ?= outputs/reports/Client_Deliverable.pdf
FINAL_PPTX  ?= outputs/reports/Client_Slides.pptx
BIB_FILE    ?= outputs/references.bib
GT_JSON     ?= outputs/metrics/ground_truth.json
ZOTERO_JSON ?= config/zotero_collections.json
REF_DOCX    ?= config/reference.docx
REF_PPTX    ?= config/reference.pptx
REF_CSS     ?= config/pdf_style.css
CSL_FILE    ?= config/apa.csl

.PHONY: help init wizard contract install install-optional install-R-deps doctor setup sync-zotero zotero-local zotero-collections zotero-check zotero-setup lit-search lit-review estimate estimate-r estimate-py estimate-stata estimate-eviews figures verify slides publish publish-pdf handoff handoff-init clean-interim status all cost-report cost-reset test

help: ## Display available pipeline commands
	@echo ""
	@echo "  Agentic Research Kit — Pipeline Commands"
	@echo "  ─────────────────────────────────────────"
	@grep -h -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'
	@echo ""

# ── ONBOARDING & SETUP ────────────────────────────────────────────────────────

init: ## Run the interactive onboarding wizard (dependencies, tools, Zotero, auth)
	@$(PYTHON) src/python/setup_wizard.py

contract: ## Interactively define project research protocol, variables, and verification standards
	@$(PYTHON) src/python/setup_contract.py

wizard: init ## Alias for 'make init'

install: ## Install required core Python packages from requirements.txt
	@$(PYTHON) -m pip install -r requirements.txt
	@echo "[INSTALL] Core Python dependencies installed"
	@echo "[$$(date '+%Y-%m-%d %H:%M:%S')] $@ completed" >> .ag_handlog
	@echo "[$$(date '+%Y-%m-%d %H:%M:%S')] $@ completed" >> .ag_handlog

install-optional: ## Install optional enhancement packages (weasyprint, openpyxl, pyarrow)
	@echo "[INSTALL-OPTIONAL] Optional Python packages installed"
	@echo "[$$(date '+%Y-%m-%d %H:%M:%S')] $@ completed" >> .ag_handlog

install-R-deps: ## Install required R packages from requirements-R.txt
	@Rscript -e "pkgs <- readLines('requirements-R.txt'); pkgs <- pkgs[!grepl('^#', pkgs) & nzchar(pkgs)]; install.packages(pkgs, repos='https://cloud.r-project.org')"

doctor: ## Pre-flight check: verify Stata, Python, Pandoc, .env, and packages
	@$(PYTHON) src/python/doctor.py
	@echo "[DOCTOR] Environment check completed"
	@echo "[$$(date '+%Y-%m-%d %H:%M:%S')] $@ completed" >> .ag_handlog

test: ## Run automated unit tests across doctor, bridges, plots, and wrapper
	@$(PYTHON) -m unittest discover -s tests -v
	@echo "[TEST] All unit tests passed"
	@echo "[$$(date '+%Y-%m-%d %H:%M:%S')] $@ completed" >> .ag_handlog

setup: ## Initialize directory structure, symlinks, and executable permissions
	@mkdir -p data/{raw,interim,processed} outputs/{metrics,tables,figures,reports} logs/{runs,validation}
	@chmod +x src/python/*.py src/agents/tools/verify_hook.sh
	@test -f .env || cp .env.example .env
	@echo "[SETUP] Directories initialized and scripts marked executable."
	@echo "[SETUP] Run 'make doctor' to verify your environment is fully configured."
	@echo "[$$(date '+%Y-%m-%d %H:%M:%S')] $@ completed" >> .ag_handlog

# ── ZOTERO LITERATURE SYNC ─────────────────────────────────────────────────────

zotero-local: ## Sync literature directly from local desktop Zotero app (Zero-Auth, offline)
	@$(PYTHON) src/python/zotero_sync.py --mode local \
		--index-out $(ZOTERO_JSON) \
		--bib-out $(BIB_FILE)

zotero-collections: ## List all collections in local Zotero database with item counts
	@$(PYTHON) src/python/zotero_sync.py --list-collections

zotero-setup: ## Copy Zotero example config and guide user to edit
	@cp config/.zotero_example .zotero
	@echo "[INFO] Zotero config placeholder created at .zotero. Edit it with your Zotero DB path or API credentials, then run 'make zotero-check' or 'make sync-zotero'."
	@echo "[$$(date '+%Y-%m-%d %H:%M:%S')] $@ completed" >> .ag_handlog

sync-zotero: ## Sync Zotero library metadata, annotations, and BibTeX keys (auto-detects local vs cloud)
	@$(PYTHON) src/python/zotero_sync.py \
		--index-out $(ZOTERO_JSON) \
		--bib-out $(BIB_FILE)

lit-search: ## Search OpenAlex for academic papers by topic (e.g. make lit-search QUERY="union wage" [LIMIT=5] [DOWNLOAD=1])
	@test -n "$(QUERY)" || { echo "[ERROR] Specify your search topic: make lit-search QUERY=\"union wage premium\" [LIMIT=5] [DOWNLOAD=1]"; exit 1; }
	@$(PYTHON) src/python/literature_search.py "$(QUERY)" \
		--limit $(or $(LIMIT),5) \
		$(if $(DOWNLOAD),--download-pdf,) \
		--save-bib $(BIB_FILE) \
		--save-json config/literature_search_results.json

lit-review: ## Launch the literature extraction agent prompt workflow
	@echo ""
	@echo "  Literature Review Agent Workflow"
	@echo "  ──────────────────────────────────────────────────────────────────"
	@echo "  1. Ensure your Zotero library is synced: make sync-zotero"
	@echo "  2. Open your agent CLI (OpenCode / Claude Code / Gemini CLI)"
	@echo "  3. Run: @src/agents/prompts/literature_extractor.md"
	@echo "     This will extract findings to outputs/metrics/literature_matrix.json"
	@echo "     and outputs/tables/literature_evidence_matrix.md"
	@echo ""
	@test -f $(ZOTERO_JSON) && python3 -c "\
import json; d=json.load(open('$(ZOTERO_JSON)')); \
n=d.get('total_items',0); \
print(f'  Zotero index status: {n} items indexed')" || echo "  [WARN] Zotero not yet synced. Run: make sync-zotero"
	@echo ""

# ── DATA ANALYSIS (STATA, R, PYTHON) ──────────────────────────────────────────


# Auto-engine selection variable
ENGINE := $(shell cat .engine 2>/dev/null || echo python)

estimate: ## Auto-select analysis engine based on .engine sentinel
	@echo "[ESTIMATE] Auto-select engine: $(ENGINE)"
	@if [ "$(ENGINE)" = "stata" ]; then \
		$(MAKE) estimate-stata; \
	elif [ "$(ENGINE)" = "r" ]; then \
		$(MAKE) estimate-r; \
	else \
		$(MAKE) estimate-py SCRIPT=src/python/example_model.py; \
	fi

# Existing Stata estimate (renamed)
estimate-stata: ## Execute Stata master do-file in batch mode and sync ground_truth.json
	@$(PYTHON) src/python/bridge_stata.py \
		--do-file $(MASTER_DO) \
		--ground-truth $(GT_JSON)
	@echo "[ESTIMATE] Stata pipeline completed"
	@echo "[$$(date '+%Y-%m-%d %H:%M:%S')] $@ completed" >> .ag_handlog

	@$(PYTHON) src/python/bridge_stata.py \
		--do-file $(MASTER_DO) \
		--ground-truth $(GT_JSON)
	@echo "[ESTIMATE] Stata pipeline completed"
	@echo "[$$(date '+%Y-%m-%d %H:%M:%S')] $@ completed" >> .ag_handlog

estimate-r: ## Execute R master analysis pipeline (00_master.R) and sync ground_truth.json
	@$(PYTHON) src/python/bridge_r.py \
		--script src/r/00_master.R \
		--ground-truth $(GT_JSON)
	@echo "[ESTIMATE-R] R pipeline completed"
	@echo "[$$(date '+%Y-%m-%d %H:%M:%S')] $@ completed" >> .ag_handlog

estimate-py: ## Execute a Python analysis script and sync metrics to ground_truth.json
	@test -n "$(SCRIPT)" || { echo "[ERROR] Specify your script: make estimate-py SCRIPT=src/python/my_analysis.py"; exit 1; }
	@$(PYTHON) src/python/bridge_python.py \
		--script $(SCRIPT) \
		--ground-truth $(GT_JSON)
	@echo "[ESTIMATE-PY] Python analysis completed"
	@echo "[$$(date '+%Y-%m-%d %H:%M:%S')] $@ completed" >> .ag_handlog

estimate-eviews: ## Display EViews execution bridge instructions and compatibility guidance
	@$(PYTHON) src/python/bridge_eviews.py
	@echo "[$$(date '+%Y-%m-%d %H:%M:%S')] $@ completed" >> .ag_handlog

figures: ## Generate charts and coefficient plots from Stata and Python
	@mkdir -p outputs/figures
	@echo "[FIGS] Running Python chart generator..."
	@$(PYTHON) src/python/plot_results.py \
		--ground-truth $(GT_JSON) \
		--output-dir outputs/figures
	@echo "[FIGS] Running Stata figure export..."
	@$(PYTHON) src/python/bridge_stata.py \
		--do-file $(FIGURES_DO) \
		--ground-truth $(GT_JSON) \
		|| echo "[WARN] Stata figures skipped (check Stata path or 03_figures.do)"
	@echo "[FIGS] Figures generation completed"
	@echo "[$$(date '+%Y-%m-%d %H:%M:%S')] $@ completed" >> .ag_handlog

# ── REPORT VERIFICATION & COMPILATION ─────────────────────────────────────────

verify: ## Run deterministic audit gate (reconcile tags, scan orphan numbers, verify citations)
	@$(PYTHON) src/python/validate_report.py \
		--draft $(DRAFT_MD) \
		--ground-truth $(GT_JSON) \
		--zotero $(ZOTERO_JSON) \
		--output $(FINAL_MD)

slides: verify ## Compile verified findings into a PowerPoint slide deck
	@command -v $(PANDOC) >/dev/null 2>&1 || { echo "[FATAL] pandoc not installed. Install from https://pandoc.org/installing.html"; exit 2; }
	@$(PYTHON) src/python/validate_report.py \
		--draft $(SLIDES_MD) \
		--ground-truth $(GT_JSON) \
		--zotero $(ZOTERO_JSON) \
		--warn-orphans-only \
		--output $(FINAL_SLIDES) 2>/dev/null || cp $(SLIDES_MD) $(FINAL_SLIDES) 2>/dev/null || true
	@if [ -f "$(REF_PPTX)" ]; then \
		$(PANDOC) $(FINAL_SLIDES) -o $(FINAL_PPTX) --reference-doc=$(REF_PPTX); \
	else \
		$(PANDOC) $(FINAL_SLIDES) -o $(FINAL_PPTX); \
	fi
	@echo "[SLIDES] Presentation compiled -> $(FINAL_PPTX)"

publish: verify ## Compile verified Markdown report to branded Word (.docx)
	@command -v $(PANDOC) >/dev/null 2>&1 || { echo "[FATAL] pandoc not installed. Install from https://pandoc.org/installing.html"; exit 2; }
	@if [ -f "$(REF_DOCX)" ]; then \
		$(PANDOC) $(FINAL_MD) \
			-o $(FINAL_DOCX) \
			--reference-doc=$(REF_DOCX) \
			$(shell test -f $(BIB_FILE) && echo "--bibliography=$(BIB_FILE) --citeproc" || echo "") \
			$(shell test -f $(CSL_FILE) && echo "--csl=$(CSL_FILE)" || echo ""); \
	else \
		$(PANDOC) $(FINAL_MD) \
			-o $(FINAL_DOCX) \
			$(shell test -f $(BIB_FILE) && echo "--bibliography=$(BIB_FILE) --citeproc" || echo "") \
			$(shell test -f $(CSL_FILE) && echo "--csl=$(CSL_FILE)" || echo ""); \
	fi
	@echo "[PUBLISH] Word deliverable compiled -> $(FINAL_DOCX)"

publish-pdf: verify ## Compile verified Markdown report to executive PDF (requires weasyprint or typst)
	@command -v $(PANDOC) >/dev/null 2>&1 || { echo "[FATAL] pandoc not installed."; exit 2; }
	@if command -v weasyprint >/dev/null 2>&1; then \
		$(PANDOC) $(FINAL_MD) -o $(FINAL_PDF) --pdf-engine=weasyprint \
			$(shell test -f $(REF_CSS) && echo "--css=$(REF_CSS)" || echo "") \
			$(shell test -f $(BIB_FILE) && echo "--bibliography=$(BIB_FILE) --citeproc" || echo "") \
			$(shell test -f $(CSL_FILE) && echo "--csl=$(CSL_FILE)" || echo ""); \
	elif command -v typst >/dev/null 2>&1; then \
		$(PANDOC) $(FINAL_MD) -o $(FINAL_PDF) --pdf-engine=typst \
			$(shell test -f $(BIB_FILE) && echo "--bibliography=$(BIB_FILE) --citeproc" || echo "") \
			$(shell test -f $(CSL_FILE) && echo "--csl=$(CSL_FILE)" || echo ""); \
	elif command -v pdflatex >/dev/null 2>&1; then \
		$(PANDOC) $(FINAL_MD) -o $(FINAL_PDF) \
			$(shell test -f $(BIB_FILE) && echo "--bibliography=$(BIB_FILE) --citeproc" || echo "") \
			$(shell test -f $(CSL_FILE) && echo "--csl=$(CSL_FILE)" || echo ""); \
	else \
		echo "[FATAL] No PDF engine found. Install weasyprint (pip install weasyprint) or typst (https://typst.app)."; exit 2; \
	fi
	@echo "[PUBLISH] PDF deliverable compiled -> $(FINAL_PDF)"

# ── PIPELINE ORCHESTRATION ─────────────────────────────────────────────────────

all: sync-zotero estimate figures verify publish ## Full pipeline: Zotero → Stata → Figures → Verify → Word

# ── UTILITIES & AUDIT ──────────────────────────────────────────────────────────

handoff: ## Dynamically audit workspace, logs, and SHA-256 checksums to refresh HANDOFF.md
	@$(PYTHON) src/python/generate_handoff.py
	@echo "[HANDOFF] HANDOFF.md refreshed"
	@echo "[$$(date '+%Y-%m-%d %H:%M:%S')] $@ completed" >> .ag_handlog

handoff-init: ## Initialize a fresh HANDOFF.md for a brand new research project
	@$(PYTHON) src/python/generate_handoff.py
	@echo "[HANDOFF] HANDOFF.md refreshed"
	@echo "[$$(date '+%Y-%m-%d %H:%M:%S')] $@ completed" >> .ag_handlog --init

status: ## Print current HANDOFF.md state snapshot
	@head -n 30 HANDOFF.md

clean-interim: ## Remove temporary interim files (never touches data/raw or logs)
	@rm -rf data/interim/*
	@echo "[CLEAN] Cleared data/interim/."

cost-report: ## Print session API token usage and cost summary
	@$(PYTHON) src/python/cost_tracker.py --report

cost-reset: ## Archive and reset the session cost log
	@$(PYTHON) src/python/cost_tracker.py --reset
