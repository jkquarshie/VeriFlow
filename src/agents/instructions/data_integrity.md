# AGENT INSTRUCTION: Data Integrity, Stata & Python Execution Standards

This document establishes immutable data governance and script execution rules across the research pipeline.

---

## 1. Immutable Raw Data Rules

1. **`data/raw/` is Strictly Read-Only:**
   * Never modify, overwrite, rename, append to, or delete any file inside `data/raw/`.
   * Never execute Stata or Python scripts with an in-place `save ..., replace` pointing to `data/raw/`.
2. **Cleaning & Transformation Stages:**
   * Raw data → `data/interim/` (intermediate merges, reshapes, temporary working files).
   * Interim data → `data/processed/` (final analysis-ready datasets with SHA-256 hashes recorded in `HANDOFF.md`).
3. **Reproducibility Code Snapshots:**
   * Whenever `bridge_stata.py` or `bridge_python.py` runs, it automatically archives a snapshot of all active `.do` or `.py` files to `logs/runs/{timestamp}_code_snapshot/`.
   * Never delete or edit snapshot folders.

---

## 2. Standardized Execution Bridges

Always execute analysis through the standardized pipeline runners:

* **Stata Pipeline:**
  ```bash
  make estimate
  # Runs: python3 src/python/bridge_stata.py --do-file src/stata/00_master.do
  ```
  Scans logs for Stata return codes (`r(198);`, `r(111);`, `r(601);`), archives logs to `logs/runs/`, and merges metrics into `ground_truth.json`.

* **Python-Native Pipeline:**
  ```bash
  make estimate-py SCRIPT=src/python/my_model.py
  # Runs: python3 src/python/bridge_python.py --script src/python/my_model.py
  ```
  Provides native Python analysis execution with the same metric export and snapshot guarantees.

---

## 3. Metric Export Conventions

Every metric intended for prose or presentation must specify:
* `metric_key`: snake_case string (e.g., `sample_size_total`, `union_premium_coef`).
* `value`: numeric value (unrounded).
* `type`: `"int"`, `"float"`, or `"bool"`.
* `decimals`: precision for rounding candidate matching (e.g., `0` for integers, `4` for regression stats).
* `unit`: `"raw"`, `"percent"`, or `"currency"`.
* `source`: script name and line number (e.g., `02_estimations.do:L19`).
