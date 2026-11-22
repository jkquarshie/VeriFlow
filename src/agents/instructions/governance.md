# AGENT INSTRUCTION: Session Governance, Reproducibility & HANDOFF Protocol

This document governs the operational lifecycle for all AI agents working within this research repository.

---

## 1. Session Startup Protocol (Before Touching Any Code)

1. **Read `HANDOFF.md` First:**
   * Identify the active pipeline stage (`1: Ingestion`, `2: Cleaning`, `3: Estimation`, `4: Lit Review`, `5: Drafting`, `6: Verified`).
   * Read the **Current Objective & Immediate Next Action**.
   * Verify the SHA-256 prefixes of locked datasets in Section 2.
2. **Verify Environment Health:**
   * Run `make doctor` to verify system binaries (Stata, Pandoc), Python libraries, and `.env` credentials.
   * If any critical check fails, resolve it before proceeding with analysis.
3. **Respect Completed Tasks:**
   * Do not re-run completed tasks in Section 3 of `HANDOFF.md` unless explicitly instructed or an input file checksum has changed.

---

## 2. Session Exit Protocol (Before Finishing Any Session)

1. **Run Verification Hook:**
   * Execute `./src/agents/tools/verify_hook.sh <modified_file>` on any updated `.do` file or `.md` report.
   * Ensure it returns exit code `0`.
2. **Update `HANDOFF.md`:**
   * Update **Last Updated** timestamp (UTC) and machine environment string.
   * Re-calculate and update SHA-256 prefixes (first 8 characters) for:
     - `data/processed/panel_clean.dta`
     - `outputs/metrics/ground_truth.json`
     - `config/zotero_collections.json`
   * Add a timestamped bullet under **Completed Tasks** with the exact run log path (`logs/runs/...` or `logs/validation/...`).
   * Document any dropped observations, methodological decisions, or open blockers.
   * State the single next command the next analyst or agent should run.

---

## 3. Cross-Machine Portability Standards

* Never use absolute local file paths (e.g., `/Users/username/...`) in scripts or configs. Use project-root relative paths (`data/processed/...`, `outputs/...`).
* Do not store API keys or private tokens in any code or markdown file. Always read from `.env` or system environment variables.
* Keep `data/raw/` strictly read-only and immutable.
