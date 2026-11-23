#!/usr/bin/env python3
"""
validate_report.py — Deterministic Audit Gate for Agentic Research & Data Pipelines.

Enforces three strict verification layers before compiling a final report:
1. Tag-to-JSON Reconciliation: Verifies every {{claimed_value|metric_key}} tag
   against canonical outputs/metrics/ground_truth.json.
2. Orphan Number Scanner: Flags untagged numbers in prose to prevent LLM-invented
   statistics from slipping through outside metric tags.
3. Zotero Citation Integrity: Verifies every [@citekey] exists in the synced
   Zotero library index (and optionally validates cited page numbers).

Exit Codes:
  0 — All checks passed; clean report written to outputs/reports/FINAL_VERIFIED.md
  1 — Discrepancies found; structured error log written to logs/validation/
  2 — Missing input files or malformed JSON/configuration
"""

import argparse
import hashlib
import json
import math
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


METRIC_TAG_PATTERN = re.compile(r"\{\{([^{}|]+)\|([a-zA-Z0-9_.-]+)\}\}")
CITATION_GROUP_PATTERN = re.compile(r"\[([^\[\]]*@[a-zA-Z0-9_:-]+[^\[\]]*)\]")
SINGLE_CITE_PATTERN = re.compile(
    r"@([a-zA-Z0-9_:-]+)(?:,\s*(?:p\.|pp\.)\s*([0-9]+(?:-[0-9]+)?))?"
)
NUMBER_PATTERN = re.compile(r"(?<![a-zA-Z0-9_.-])[-+]?\d[\d,]*(?:\.\d+)?%?(?![a-zA-Z0-9_.-])")

ALLOWED_CONTEXT_NUMBERS = {"0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10"}
YEAR_PATTERN = re.compile(r"^(19|20)\d{2}$")


def compute_sha256(filepath: Path) -> str:
    """Return full SHA-256 hex digest of a file."""
    hasher = hashlib.sha256()
    with filepath.open("rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def parse_claimed_number(raw_str: str) -> Tuple[Optional[float], bool]:
    """Parse human-formatted number string into (float_value, is_percentage)."""
    cleaned = raw_str.strip()
    is_pct = cleaned.endswith("%")
    if is_pct:
        cleaned = cleaned[:-1].strip()
    cleaned = cleaned.lstrip("$€£₵").replace(",", "").strip()
    try:
        return float(cleaned), is_pct
    except ValueError:
        return None, is_pct


def reconcile_metric(
    claimed_str: str,
    metric_key: str,
    ground_truth: Dict[str, Any],
    default_tol: float = 1e-3,
) -> Tuple[bool, str]:
    """Compare a single {{claimed_str|metric_key}} tag against ground_truth.json."""
    if metric_key not in ground_truth:
        return False, f"Unknown metric key '{metric_key}' (not found in ground_truth.json)."

    entry = ground_truth[metric_key]
    if not isinstance(entry, dict) or "value" not in entry:
        return False, f"Malformed ground_truth entry for '{metric_key}' (missing 'value')."

    gt_raw = entry["value"]
    gt_type = entry.get("type", "float")
    decimals = entry.get("decimals", None)
    tolerance = entry.get("tolerance", default_tol)

    if gt_type == "str":
        if claimed_str.strip() == str(gt_raw).strip():
            return True, "OK"
        return (
            False,
            f"String mismatch for '{metric_key}': claimed '{claimed_str}', expected '{gt_raw}'.",
        )

    claimed_num, is_pct = parse_claimed_number(claimed_str)
    if claimed_num is None:
        return (
            False,
            f"Unparseable numeric claim '{claimed_str}' for metric '{metric_key}'.",
        )

    try:
        gt_num = float(gt_raw)
    except (TypeError, ValueError):
        return False, f"Non-numeric ground truth '{gt_raw}' for numeric metric '{metric_key}'."

    gt_unit = entry.get("unit", "raw")
    candidates = [gt_num]
    if is_pct and gt_unit != "percent" and abs(gt_num) <= 1.0:
        candidates.append(gt_num * 100.0)

    if decimals is not None:
        candidates = [round(c, int(decimals)) for c in candidates]
        effective_tol = max(tolerance, 0.5 * (10 ** (-int(decimals))))
    else:
        effective_tol = tolerance

    for candidate in candidates:
        if math.isclose(claimed_num, candidate, rel_tol=0.0, abs_tol=effective_tol):
            return True, "OK"

    return (
        False,
        f"Numeric mismatch for '{metric_key}': claimed '{claimed_str}' ({claimed_num}), "
        f"expected {candidates[0]} (source: {entry.get('source', 'unspecified')}).",
    )


def scan_orphan_numbers(
    text: str,
    allow_small_integers: bool = True,
    allow_years: bool = True,
) -> List[Dict[str, Any]]:
    """Scan prose outside tags, citations, headings, and code blocks for untagged numbers."""
    orphans: List[Dict[str, Any]] = []
    in_code_block = False

    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        stripped = raw_line.strip()

        if stripped.startswith("```"):
            in_code_block = not in_code_block
            continue
        if in_code_block:
            continue
        if stripped.startswith("#"):
            continue

        scrubbed = METRIC_TAG_PATTERN.sub(" __TAG__ ", raw_line)
        scrubbed = CITATION_GROUP_PATTERN.sub(" __CITE__ ", scrubbed)
        scrubbed = re.sub(r"`[^`]+`", " __CODE__ ", scrubbed)
        scrubbed = re.sub(r"^\s*\d+\.\s+", "", scrubbed)
        scrubbed = re.sub(
            r"\b(?:Table|Figure|Fig\.|Section|Appendix|Wave|Round|Model|Column)\s+\d+\b",
            " __REF__ ",
            scrubbed,
            flags=re.IGNORECASE,
        )

        for match in NUMBER_PATTERN.finditer(scrubbed):
            token = match.group(0)
            clean_digits = token.rstrip("%").replace(",", "").lstrip("+-")

            if allow_small_integers and clean_digits in ALLOWED_CONTEXT_NUMBERS and "%" not in token:
                continue
            if allow_years and YEAR_PATTERN.match(clean_digits) and "%" not in token:
                continue

            orphans.append(
                {
                    "line": line_no,
                    "token": token,
                    "context": raw_line.strip(),
                }
            )

    return orphans


def verify_citations(
    text: str,
    zotero_index: Dict[str, Any],
) -> Tuple[int, List[Dict[str, Any]]]:
    """Verify all [@citekey] references against synced Zotero metadata."""
    errors: List[Dict[str, Any]] = []
    total_checked = 0

    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        for group_match in CITATION_GROUP_PATTERN.finditer(raw_line):
            group_text = group_match.group(1)
            for cite_match in SINGLE_CITE_PATTERN.finditer(group_text):
                total_checked += 1
                citekey = cite_match.group(1)
                page_ref = cite_match.group(2)

                if citekey not in zotero_index:
                    errors.append(
                        {
                            "line": line_no,
                            "type": "citation_missing",
                            "citekey": citekey,
                            "message": f"Citation key '@{citekey}' not found in Zotero library index.",
                        }
                    )
                    continue

                item_meta = zotero_index[citekey]
                extracted_pages = item_meta.get("extracted_pages")
                if page_ref and isinstance(extracted_pages, list) and extracted_pages:
                    start_page = int(page_ref.split("-")[0])
                    if start_page not in extracted_pages:
                        errors.append(
                            {
                                "line": line_no,
                                "type": "citation_page_unverified",
                                "citekey": citekey,
                                "message": (
                                    f"Page {page_ref} cited for '@{citekey}' was not found in "
                                    f"extracted Zotero notes (indexed pages: {extracted_pages})."
                                ),
                            }
                        )

    return total_checked, errors


def strip_metric_tags(text: str) -> str:
    """Replace {{claimed_value|metric_key}} with clean claimed_value for final publication."""
    return METRIC_TAG_PATTERN.sub(lambda m: m.group(1).strip(), text)


def run_validation(
    draft_path: Path,
    gt_path: Path,
    zotero_path: Path,
    output_path: Path,
    log_dir: Path,
    strict_orphans: bool = True,
) -> int:
    """Execute full validation suite and write structured audit log."""
    for required_file, label in [
        (draft_path, "Draft report"),
        (gt_path, "Ground-truth metrics JSON"),
    ]:
        if not required_file.exists():
            print(f"[FATAL] {label} not found at: {required_file}", file=sys.stderr)
            return 2

    try:
        draft_text = draft_path.read_text(encoding="utf-8")
        ground_truth = json.loads(gt_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"[FATAL] Failed to load input files: {exc}", file=sys.stderr)
        return 2

    zotero_index: Dict[str, Any] = {}
    if zotero_path.exists():
        try:
            zotero_data = json.loads(zotero_path.read_text(encoding="utf-8"))
            zotero_index = zotero_data.get("items", zotero_data)
        except json.JSONDecodeError as exc:
            print(f"[FATAL] Malformed Zotero index JSON: {exc}", file=sys.stderr)
            return 2

    errors: List[Dict[str, Any]] = []
    warnings: List[Dict[str, Any]] = []

    tags_checked = 0
    for line_no, raw_line in enumerate(draft_text.splitlines(), start=1):
        for match in METRIC_TAG_PATTERN.finditer(raw_line):
            tags_checked += 1
            claimed_val, metric_key = match.group(1), match.group(2)
            ok, msg = reconcile_metric(claimed_val, metric_key, ground_truth)
            if not ok:
                errors.append(
                    {
                        "line": line_no,
                        "type": "metric_mismatch",
                        "metric_key": metric_key,
                        "claimed": claimed_val,
                        "message": msg,
                    }
                )

    orphans = scan_orphan_numbers(draft_text)
    for orphan in orphans:
        record = {
            "line": orphan["line"],
            "type": "orphan_number",
            "token": orphan["token"],
            "message": (
                f"Untagged number '{orphan['token']}' found in prose. Bind to a ground_truth.json "
                f"key via '{{{{{orphan['token']}|metric_key}}}}' or verify it is non-analytical."
            ),
            "context": orphan["context"],
        }
        if strict_orphans:
            errors.append(record)
        else:
            warnings.append(record)

    citations_checked, cite_errors = verify_citations(draft_text, zotero_index)
    errors.extend(cite_errors)

    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    file_stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H%M%S")
    passed = len(errors) == 0

    audit_report = {
        "timestamp_utc": timestamp,
        "status": "PASSED" if passed else "FAILED",
        "inputs": {
            "draft_report": str(draft_path),
            "draft_sha256": compute_sha256(draft_path),
            "ground_truth": str(gt_path),
            "ground_truth_sha256": compute_sha256(gt_path),
            "zotero_index": str(zotero_path) if zotero_path.exists() else None,
        },
        "summary": {
            "metric_tags_checked": tags_checked,
            "citations_checked": citations_checked,
            "errors_count": len(errors),
            "warnings_count": len(warnings),
        },
        "errors": errors,
        "warnings": warnings,
    }

    log_dir.mkdir(parents=True, exist_ok=True)
    audit_log_path = log_dir / f"audit_{file_stamp}.json"
    audit_log_path.write_text(json.dumps(audit_report, indent=2), encoding="utf-8")

    if passed:
        clean_markdown = strip_metric_tags(draft_text)
        disclaimer = (
            "> **Verification Notice**: Text-to-code numerical reconciliation passed. "
            "All empirical claims reconcile with canonical execution logs. "
            "(Validates reporting fidelity; does not replace methodological peer review).\n\n"
        )
        final_output = disclaimer + clean_markdown
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(final_output, encoding="utf-8")
        print(
            f"[PASS] Text-to-code reconciliation succeeded ({tags_checked} metrics, {citations_checked} citations). "
            f"Clean report written to {output_path}"
        )
        print(f"[LOG]  Reconciliation certificate saved to {audit_log_path}")
        return 0

    print(f"[FAIL] Text-to-code reconciliation failed with {len(errors)} error(s):", file=sys.stderr)
    for err in errors:
        print(f"  - Line {err['line']} [{err['type']}]: {err['message']}", file=sys.stderr)
    print(f"[LOG]  Full reconciliation diff saved to {audit_log_path}", file=sys.stderr)
    return 1


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Deterministic verification gate for AI-drafted empirical reports."
    )
    parser.add_argument(
        "--draft",
        type=Path,
        default=Path("outputs/reports/draft_report.md"),
        help="Path to agent-generated draft report containing {{val|key}} tags.",
    )
    parser.add_argument(
        "--ground-truth",
        type=Path,
        default=Path("outputs/metrics/ground_truth.json"),
        help="Path to canonical ground_truth.json exported by Stata/Python.",
    )
    parser.add_argument(
        "--zotero",
        type=Path,
        default=Path("config/zotero_collections.json"),
        help="Path to synced Zotero library index JSON.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("outputs/reports/FINAL_VERIFIED.md"),
        help="Destination path for clean, verified Markdown report.",
    )
    parser.add_argument(
        "--log-dir",
        type=Path,
        default=Path("logs/validation"),
        help="Directory for timestamped JSON audit certificates.",
    )
    parser.add_argument(
        "--warn-orphans-only",
        action="store_true",
        help="Log untagged numbers as warnings instead of blocking compilation.",
    )

    args = parser.parse_args()
    exit_code = run_validation(
        draft_path=args.draft,
        gt_path=args.ground_truth,
        zotero_path=args.zotero,
        output_path=args.output,
        log_dir=args.log_dir,
        strict_orphans=not args.warn_orphans_only,
    )
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
