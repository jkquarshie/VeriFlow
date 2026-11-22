#!/usr/bin/env python3
"""
generate_handoff.py — Dynamic Project State & Audit Handoff Generator.

Responsibilities:
1. Audit local system environment (Python, Stata, R, Pandoc, WeasyPrint, Zotero).
2. Compute SHA-256 cryptographic checksums of all active data, metrics, and report deliverables.
3. Ingest outputs/metrics/ground_truth.json to summarize verified empirical metrics.
4. Scan logs/runs/ and logs/validation/ to document recent pipeline milestones and audit runs.
5. Dynamically write or refresh HANDOFF.md so any agent or researcher can seamlessly resume
   the project on any other machine or working environment.
6. Support --init to generate a clean, initialized handoff template for a brand new project.
"""

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

TRACKED_FILES = [
    ("data/processed/panel_clean.dta", "Cleaned Empirical Panel Dataset (Stata binary)"),
    ("data/processed/panel_clean.csv", "Cleaned Empirical Panel Dataset (Universal CSV)"),
    ("outputs/metrics/ground_truth.json", "Single Source of Truth Metric Registry"),
    ("outputs/metrics/stata_raw_metrics.csv", "Stata Batch Empirical Metric Export"),
    ("outputs/metrics/r_raw_metrics.csv", "R Batch Empirical Metric Export"),
    ("outputs/reports/draft_report.md", "Draft Findings Memo (Parameterized Tags)"),
    ("outputs/reports/FINAL_VERIFIED.md", "Verified Publication Report (Zero Hallucination)"),
    ("outputs/reports/Client_Deliverable.pdf", "Executive PDF Deliverable (WeasyPrint)"),
    ("outputs/reports/Client_Deliverable.docx", "Executive Word Deliverable (Pandoc Reference)"),
    ("outputs/reports/Client_Slides.pptx", "Executive Presentation Deck (Pandoc PPTX)"),
    ("config/zotero_collections.json", "Zotero Literature Registry & Metadata Index"),
    ("config/literature_search_results.json", "Topic Literature Search Results (OpenAlex)"),
    ("outputs/references.bib", "Project BibTeX Bibliography File"),
]


def compute_sha256(path: Path) -> Optional[str]:
    """Compute SHA-256 hash if file exists, else None."""
    try:
        if not path.exists():
            return None
        hasher = hashlib.sha256()
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                hasher.update(chunk)
        return hasher.hexdigest()
    except (PermissionError, OSError):
        return None


def detect_command_version(cmd: str, version_arg: str = "--version") -> Optional[str]:
    """Detect presence and version string of a system binary."""
    p = shutil.which(cmd)
    if not p and Path(cmd).exists():
        p = cmd
    if not p:
        return None
    try:
        res = subprocess.run([p, version_arg], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=5)
        first_line = res.stdout.strip().splitlines()[0] if res.stdout.strip() else "Installed"
        return f"{p} ({first_line[:60]})"
    except Exception:
        return f"{p} (Installed)"


def get_git_info() -> Dict[str, str]:
    """Get current git status if inside a repository."""
    info = {"is_git": "No", "branch": "—", "commit": "—", "dirty": "—"}
    if shutil.which("git"):
        try:
            res = subprocess.run(["git", "rev-parse", "--is-inside-work-tree"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
            if res.returncode == 0 and "true" in res.stdout:
                info["is_git"] = "Yes"
                b = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], stdout=subprocess.PIPE, text=True).stdout.strip()
                c = subprocess.run(["git", "rev-parse", "--short", "HEAD"], stdout=subprocess.PIPE, text=True).stdout.strip()
                s = subprocess.run(["git", "status", "--porcelain"], stdout=subprocess.PIPE, text=True).stdout.strip()
                dirty_count = len(s.splitlines()) if s else 0
                info["branch"] = b or "main"
                info["commit"] = c or "initial"
                info["dirty"] = f"{dirty_count} uncommitted file(s)" if dirty_count else "Clean"
        except Exception:
            pass
    return info


def get_latest_audit_log(validation_dir: Path) -> Optional[Path]:
    """Find the most recent audit certificate JSON."""
    if not validation_dir.exists():
        return None
    logs = sorted(validation_dir.glob("audit_*.json"), key=os.path.getmtime, reverse=True)
    return logs[0] if logs else None


def get_latest_run_logs(runs_dir: Path) -> List[Path]:
    """Find the top 5 most recent execution logs in logs/runs/."""
    if not runs_dir.exists():
        return []
    logs = [p for p in sorted(runs_dir.iterdir(), key=os.path.getmtime, reverse=True) if p.is_file() and p.suffix == ".log"]
    return logs[:5]


def load_ground_truth(gt_path: Path) -> Dict[str, Any]:
    """Load ground_truth.json."""
    if not gt_path.exists():
        return {}
    try:
        with gt_path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def generate_handoff_markdown(is_init: bool = False) -> str:
    """Generate complete markdown content for HANDOFF.md."""
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    sys_name = platform.system()
    py_ver = f"{sys.executable} (Python {platform.python_version()})"

    stata_cand = os.environ.get("STATA_BIN") or shutil.which("stata-mp") or shutil.which("stata-se") or shutil.which("stata") or "/Applications/Stata/StataMP.app/Contents/MacOS/stata-mp"
    stata_status = detect_command_version(str(stata_cand), "-v") or ("Available at " + str(stata_cand) if Path(str(stata_cand)).exists() else "Not found")

    r_cand = os.environ.get("R_BIN") or shutil.which("Rscript") or "/opt/homebrew/bin/Rscript"
    r_status = detect_command_version(str(r_cand), "--version") or "Not found"

    pandoc_status = detect_command_version("pandoc", "--version") or "Not installed"
    weasyprint_status = detect_command_version("weasyprint", "--version") or "Not installed"

    # Zotero local check (safe against sandbox PermissionError)
    zotero_db = Path.home() / "Zotero" / "zotero.sqlite"
    try:
        if zotero_db.exists():
            zotero_status = f"Local SQLite Detected ({zotero_db})"
        else:
            zotero_status = "Cloud API / Unconfigured"
    except (PermissionError, OSError):
        zotero_status = "Local Zotero App (Permission Restricted in Sandbox)"

    git_info = get_git_info()
    gt_data = load_ground_truth(Path("outputs/metrics/ground_truth.json"))
    latest_audit = get_latest_audit_log(Path("logs/validation"))
    recent_runs = get_latest_run_logs(Path("logs/runs"))

    lines = [
        "# Project Handoff & State Snapshot",
        "",
        f"> **Generated:** `{now_utc}`  ",
        f"> **Mode:** `{'Fresh Project Initialization' if is_init else 'Active Checkpoint & Audit Handoff'}`  ",
        f"> **Environment:** `{sys_name} ({platform.machine()})` | Python: `{platform.python_version()}`",
        "",
        "---",
        "",
        "## 1. Quick Resume Commands (For New Machine or Session)",
        "",
        "To immediately resume, verify, or re-run this research pipeline on another computer:",
        "",
        "```bash",
        "# 1. Setup directories, script permissions, and instruction symlinks",
        "make setup",
        "",
        "# 2. Run pre-flight environment diagnostic",
        "make doctor",
        "",
        "# 3. Run analysis (choose your engine)",
        "make estimate     # Stata pipeline",
        "make estimate-r   # R pipeline",
        "make estimate-py SCRIPT=src/python/example_model.py # Python pipeline",
        "",
        "# 4. Generate high-resolution publication figures",
        "make figures",
        "",
        "# 5. Run deterministic verification & generate executive deliverables",
        "make verify       # Enforce zero-hallucination audit gate",
        "make publish      # Compile branded Word deliverable (.docx)",
        "make publish-pdf  # Compile executive PDF deliverable (.pdf)",
        "make slides       # Compile PowerPoint presentation (.pptx)",
        "```",
        "",
        "---",
        "",
        "## 2. System & Dependency Environment",
        "",
        "| Component | Status / Path | Purpose |",
        "| :--- | :--- | :--- |",
        f"| **Python Runtime** | `{py_ver}` | Core orchestration & audit gate |",
        f"| **Stata Engine** | `{stata_status}` | Econometric estimation |",
        f"| **R Engine** | `{r_status}` | Statistical estimation & data prep |",
        f"| **Pandoc CLI** | `{pandoc_status}` | Word & PowerPoint deliverable generation |",
        f"| **WeasyPrint** | `{weasyprint_status}` | Direct executive PDF compilation |",
        f"| **Zotero Integration** | `{zotero_status}` | Offline / local literature synchronization |",
        f"| **Git Version Control** | `{git_info['branch']} @ {git_info['commit']} ({git_info['dirty']})` | Provenance tracking |",
        "",
        "---",
        "",
        "## 3. Cryptographic Checksum Registry (SHA-256 Audit Trail)",
        "",
        "Every data file, metric registry, and compiled deliverable is tracked with cryptographic hashes to prevent tampering or silent data drift:",
        "",
        "| Artifact Path | Description | SHA-256 Digest | Status |",
        "| :--- | :--- | :--- | :--- |",
    ]

    for path_str, desc in TRACKED_FILES:
        p = Path(path_str)
        sha = compute_sha256(p)
        if sha:
            lines.append(f"| `{path_str}` | {desc} | `{sha[:12]}...` | Present |")
        else:
            lines.append(f"| `{path_str}` | {desc} | *None (Pending)* | Not Created |")

    lines.extend([
        "",
        "---",
        "",
        "## 4. Empirical Ground-Truth Metrics Registry",
        "",
        "The active values registered in `outputs/metrics/ground_truth.json`:",
        "",
    ])

    if gt_data:
        lines.extend([
            "| Metric Identifier | Value | Type | Decimals | Provenance Source | Last Synchronized (UTC) |",
            "| :--- | :--- | :--- | :--- | :--- | :--- |",
        ])
        for k, v in sorted(gt_data.items()):
            val = v.get("value")
            if isinstance(val, float):
                v_str = f"{val:.4f}" if abs(val) < 1 else f"{val:,.2f}"
                if "pvalue" in k and val < 0.0001:
                    v_str = f"{val:.2e} (< 0.001)"
            else:
                v_str = f"{val:,}" if isinstance(val, int) else str(val)

            t = v.get("type", "—")
            dec = str(v.get("decimals", "—"))
            src = v.get("source", "—")
            ts = v.get("updated_utc", "—")
            lines.append(f"| `{k}` | **{v_str}** | `{t}` | `{dec}` | `{src}` | `{ts}` |")
    else:
        lines.append("*No ground-truth metrics currently registered. Run `make estimate` or `make estimate-r`.*")

    lines.extend([
        "",
        "---",
        "",
        "## 5. Verification & Audit History",
        "",
    ])

    if latest_audit:
        lines.append(f"- **Latest Audit Certificate:** [`{latest_audit.name}`](file://{latest_audit.resolve()})")
        try:
            with latest_audit.open("r", encoding="utf-8") as f:
                audit_content = json.load(f)
                lines.append(f"  - Gate Status: **{audit_content.get('status', 'UNKNOWN')}**")
                lines.append(f"  - Metrics Verified: `{audit_content.get('metrics_verified_count', 0)}`")
                lines.append(f"  - Untagged Orphan Numbers: `{len(audit_content.get('orphan_numbers_found', []))}`")
                lines.append(f"  - Timestamp: `{audit_content.get('timestamp_utc', '—')}`")
        except Exception:
            pass
    else:
        lines.append("- *No validation audit logs found. Run `make verify`.*")

    if recent_runs:
        lines.append("- **Recent Execution Logs:**")
        for r_log in recent_runs:
            lines.append(f"  - [`{r_log.name}`](file://{r_log.resolve()})")

    lines.extend([
        "",
        "---",
        "",
        "## 6. Prime Directive & Governance Reminder",
        "",
        "1. **Never Cite Without Reconciliation**: All numbers in report prose MUST use `{{formatted_value|metric_key}}` syntax matching `ground_truth.json`.",
        "2. **Immutable Raw Data**: Never modify files in `data/raw/`.",
        "3. **Zero Orphan Numbers**: Any numeric claim not tagged with an approved key is rejected at the audit gate with exit code 1.",
        "4. **Full Provenance**: Code snapshots are archived in `logs/runs/` with every execution run.",
        "",
    ])

    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate dynamic HANDOFF.md project state snapshot.")
    parser.add_argument("--init", action="store_true", help="Initialize fresh HANDOFF.md for a brand new project")
    parser.add_argument("--output", default="HANDOFF.md", help="Output file path (default: HANDOFF.md)")
    args = parser.parse_args()

    out_path = Path(args.output)
    content = generate_handoff_markdown(is_init=args.init)
    out_path.write_text(content, encoding="utf-8")

    mode_label = "Initialized fresh" if args.init else "Dynamically regenerated"
    print(f"[HANDOFF] {mode_label} project state snapshot -> {out_path.resolve()}")


if __name__ == "__main__":
    main()
