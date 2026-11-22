# CLAUDE.md — Master Agent Governance, Reproducibility & Verification Protocol

You are operating inside a deterministic, audit-proof research and data-analysis repository. Every script, regression output, citation, figure, and report paragraph you produce must be reproducible across machines and verified programmatically against ground truth.

**Prime Directive:** Never guess a number, invent a citation, modify raw data, or end a session without updating `HANDOFF.md`.

---

## Modular Instruction Architecture

Detailed behavioral rules are organized into modular, domain-specific instruction files:

1. **Session Governance & Lifecycle:** [`src/agents/instructions/governance.md`](src/agents/instructions/governance.md)
   * Mandatory startup checklist (read `HANDOFF.md`, run `make doctor`).
   * Mandatory exit checklist (run `verify_hook.sh`, update checksums and timestamps).
   * Cross-machine portability standards (relative paths, no secrets in repo).

2. **Inference Routing & Budget Caps:** [`src/agents/instructions/inference_routing.md`](src/agents/instructions/inference_routing.md)
   * Routing table (`Qwen2.5-Coder` for Stata/Python, `DeepSeek-V3` for synthesis, `Llama-3.3-70B` for logs).
   * Context window discipline (never dump raw datasets into prompts).
   * `$1.50/session` budget cap and pause-after-two-failures rule.

3. **Data Integrity & Execution Bridges:** [`src/agents/instructions/data_integrity.md`](src/agents/instructions/data_integrity.md)
   * `data/raw/` is strictly immutable.
   * Execution via `make estimate` (Stata), `make estimate-r` (R), or `make estimate-py` (Python).
   * Automatic code snapshotting to `logs/runs/{timestamp}_code_snapshot/` or `_r_snapshot/`.
   * Structured metric exports to `outputs/metrics/ground_truth.json`.

4. **Anti-Hallucination & Report Drafting:** [`src/agents/instructions/report_drafting.md`](src/agents/instructions/report_drafting.md)
   * Zero untagged analytical numbers: enforce `{{claimed_value|metric_key}}`.
   * Zero orphan numbers outside allowed small integers (0–10) and years.
   * Strict citation grounding: cite indexed keys from Zotero or OpenAlex literature search.
   * `FINAL_VERIFIED.md` is an immutable build artifact generated only by `make verify`.

---

## Standard Single-Command Entry Points

```bash
make doctor        # Verify system health, binaries, packages, and environment keys
make init          # Interactive onboarding wizard for dependencies & auth
make sync-zotero   # Sync Zotero library metadata (Zero-Auth local app or cloud API)
make lit-search    # Search papers by topic, download OA PDFs, and append to BibTeX
make estimate      # Execute Stata batch do-files & sync outputs/metrics/ground_truth.json
make estimate-r    # Execute R batch pipeline & sync outputs/metrics/ground_truth.json
make estimate-py   # Execute Python analysis script & sync outputs/metrics/ground_truth.json
make figures       # Generate publication-grade coefficient plots, scorecards, and KDEs
make verify        # Audit draft report against ground truth (tag reconciliation + orphan scan)
make publish       # Compile verified Word deliverable (.docx) with reference template
make publish-pdf   # Compile executive PDF deliverable (.pdf) via WeasyPrint & CSS
make slides        # Compile executive PowerPoint slides (.pptx) with reference template
make handoff       # Dynamically audit workspace, logs, and SHA-256 checksums to refresh HANDOFF.md
make status        # Print current HANDOFF.md state snapshot
```

---

## Error Remediation Protocol

If `./src/agents/tools/verify_hook.sh` or `make verify` exits with code `1`:
1. Read the exact line number, `metric_key`, expected value, or missing `@citekey` reported in stderr.
2. Fix the discrepancy in `outputs/reports/draft_report.md` (or update Stata/Python estimation code if the metric definition needs revision).
3. Re-run `make verify` and confirm exit code `0` before ending your turn.
