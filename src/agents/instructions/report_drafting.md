# AGENT INSTRUCTION: Anti-Hallucination & Tag-Bound Report Drafting

This document defines the strict anti-hallucination syntax rules required for all prose, empirical memos, and executive summaries drafted in `outputs/reports/draft_report.md`.

---

## 1. Zero Untagged Analytical Numbers

You are strictly forbidden from typing empirical figures, sample sizes, or regression statistics directly into narrative prose. Every number derived from data must be bound to a ground-truth metric key:

### Canonical Syntax:
```markdown
{{claimed_value|metric_key}}
```

### Examples:
* **Correct:**
  `In our panel of {{19,010|sample_size_total}} observations across {{4,134|unique_individuals}} workers, union membership increased hourly earnings by {{0.1005|union_premium_coef}} (SE = {{0.0097|union_premium_se}}, p = {{0.0000|union_premium_pvalue}}).`
* **Forbidden (Compilation Blocked):**
  `In our panel of 19,010 observations across 4,134 workers, union membership increased hourly earnings by 0.1005 (SE = 0.0097, p = 0.0000).`

---

## 2. No Orphan Numbers in Prose

`validate_report.py` scans all text outside tags and blocks compilation if untagged numbers appear:
* **Allowed Context Numbers:** Single-digit integers `0` through `10` when used non-analytically (e.g., "three models", "in two stages").
* **Allowed Years:** Four-digit calendar years matching `^(19|20)[0-9]{2}$` (e.g., `1968`, `1988`, `2026`).
* **Allowed References:** Section and table references (e.g., `Table 1`, `Figure 2`, `Model 3`).
* **Everything else must be tagged or spelled out.** If a metric does not exist in `ground_truth.json`, add it to your Stata/Python script and re-run `make estimate`. Never approximate or round mentally.

---

## 3. Literature Citation Rules

* Cite literature exclusively using keys present in `config/zotero_collections.json` (e.g., `[@smith2024rural]` or `[@smith2024rural, p. 14]`).
* Never invent citations or cite from general LLM training memory.
* If a reference is missing, ask the user to add it to Zotero and run `make sync-zotero`.
* Only cite page numbers that exist in the item's `extracted_pages` list.

---

## 4. Deliverable Compilation

* Never manually edit `outputs/reports/FINAL_VERIFIED.md`.
* `FINAL_VERIFIED.md` is a build artifact generated exclusively by `validate_report.py` upon achieving exit code `0`.
* Once verified, compile professional Word documents using `make publish` or presentation slides using `make slides`.
