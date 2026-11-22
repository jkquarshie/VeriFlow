#!/usr/bin/env python3
"""
bridge_r.py — Deterministic R-to-Python Execution & Metric Export Bridge.

Responsibilities:
1. Locate Rscript binary automatically (or via R_BIN in .env) across macOS, Linux, and Windows.
2. Snapshot R scripts in src/r/ into logs/runs/{timestamp}_r_snapshot/ for reproducibility audit.
3. Execute target R script in batch mode and archive stdout/stderr into logs/runs/{timestamp}_{script}.log.
4. Scan R execution log for runtime errors ('Error in', 'Execution halted').
5. Ingest outputs/metrics/r_raw_metrics.csv and merge into outputs/metrics/ground_truth.json with SHA-256 tracking.
"""

import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

COMMON_R_BINARIES = [
    "Rscript",
    "/opt/homebrew/bin/Rscript",
    "/usr/local/bin/Rscript",
    "/usr/bin/Rscript",
    "/Library/Frameworks/R.framework/Resources/bin/Rscript",
    r"C:\Program Files\R\R-4.3.0\bin\Rscript.exe",
    r"C:\Program Files\R\R-4.2.0\bin\Rscript.exe",
]


def resolve_r_binary(explicit_bin: Optional[str] = None) -> str:
    """Resolve the Rscript executable path from CLI arg, env var, or standard system locations."""
    candidates = []
    if explicit_bin:
        candidates.append(explicit_bin)
    env_bin = os.environ.get("R_BIN")
    if env_bin:
        candidates.append(env_bin)
    candidates.extend(COMMON_R_BINARIES)

    for candidate in candidates:
        if not candidate:
            continue
        try:
            resolved = shutil.which(candidate) or (candidate if Path(candidate).exists() else None)
            if resolved:
                return str(resolved)
        except (PermissionError, OSError):
            continue

    raise FileNotFoundError(
        "Could not locate Rscript executable. Install R (https://cran.r-project.org/) or set R_BIN in .env."
    )


def compute_sha256(filepath: Path) -> str:
    """Return full SHA-256 hex digest of a file."""
    hasher = hashlib.sha256()
    with filepath.open("rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def snapshot_r_files(src_r_dir: Path, log_dir: Path, timestamp: str) -> Path:
    """Archive all .R files in src/r/ at time of execution for reproducibility audit."""
    snapshot_dir = log_dir / f"{timestamp}_r_snapshot"
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    if src_r_dir.exists():
        for r_file in src_r_dir.glob("*.R"):
            shutil.copy2(r_file, snapshot_dir / r_file.name)
    return snapshot_dir


def execute_r_script(r_bin: str, script_path: Path, log_path: Path) -> Tuple[int, str]:
    """Execute target R script in batch mode and capture stdout/stderr to log file."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [r_bin, str(script_path.resolve())]

    print(f"[RUN]  Executing R batch: {' '.join(cmd)}")
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

    log_path.write_text(result.stdout, encoding="utf-8")
    return result.returncode, result.stdout


def scan_r_log_for_errors(log_path: Path) -> List[str]:
    """Scan R execution log for runtime fatal errors."""
    if not log_path.exists():
        return ["Log file not found."]

    errors = []
    lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    for idx, line in enumerate(lines, start=1):
        if line.startswith("Error in ") or "Execution halted" in line:
            errors.append(f"Line {idx}: {line.strip()}")
    return errors


def ingest_r_metrics_csv(csv_path: Path) -> Dict[str, Dict[str, Any]]:
    """Parse outputs/metrics/r_raw_metrics.csv into standardized metric registry entries."""
    if not csv_path.exists():
        raise FileNotFoundError(f"Expected metrics CSV not found: {csv_path}")

    metrics = {}
    with csv_path.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            key = row["metric_key"].strip()
            val_raw = row["metric_value"].strip()
            m_type = row.get("type", "float").strip()
            decimals = int(row.get("decimals", 4))
            unit = row.get("unit", "raw").strip()
            source = row.get("source", str(csv_path)).strip()

            if m_type == "int":
                parsed_val: Any = int(float(val_raw))
            else:
                parsed_val = float(val_raw)

            metrics[key] = {
                "value": parsed_val,
                "type": m_type,
                "unit": unit,
                "source": source,
                "updated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "decimals": decimals,
            }
    return metrics


def merge_into_ground_truth(new_metrics: Dict[str, Dict[str, Any]], ground_truth_path: Path) -> str:
    """Merge new metrics into ground_truth.json, preserving un-overwritten entries."""
    ground_truth_path.parent.mkdir(parents=True, exist_ok=True)
    existing: Dict[str, Any] = {}
    if ground_truth_path.exists():
        try:
            with ground_truth_path.open("r", encoding="utf-8") as f:
                existing = json.load(f)
        except json.JSONDecodeError:
            existing = {}

    existing.update(new_metrics)
    with ground_truth_path.open("w", encoding="utf-8") as f:
        json.dump(existing, f, indent=2)

    return compute_sha256(ground_truth_path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Deterministic R execution and metric extraction bridge.")
    parser.add_argument("--script", default="src/r/00_master.R", help="Path to R script to execute (default: src/r/00_master.R)")
    parser.add_argument("--r-bin", default=None, help="Explicit path to Rscript binary")
    parser.add_argument("--metrics-csv", default="outputs/metrics/r_raw_metrics.csv", help="Path to exported CSV metrics")
    parser.add_argument("--ground-truth", default="outputs/metrics/ground_truth.json", help="Path to ground_truth.json")
    parser.add_argument("--log-dir", default="logs/runs", help="Directory for execution logs and code snapshots")
    args = parser.parse_args()

    script_path = Path(args.script)
    if not script_path.exists():
        print(f"[FAIL] Target R script does not exist: {script_path}", file=sys.stderr)
        sys.exit(1)

    try:
        r_bin = resolve_r_binary(args.r_bin)
    except FileNotFoundError as err:
        print(f"[FAIL] {err}", file=sys.stderr)
        sys.exit(2)

    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H%M%S")
    log_dir = Path(args.log_dir)
    snapshot_dir = snapshot_r_files(script_path.parent, log_dir, timestamp)
    print(f"[SNAP] R script snapshot archived at: {snapshot_dir}")

    log_path = log_dir / f"{timestamp}_{script_path.stem}.log"
    returncode, _ = execute_r_script(r_bin, script_path, log_path)

    errors = scan_r_log_for_errors(log_path)
    if returncode != 0 or errors:
        print(f"[FAIL] R execution encountered errors (exit code: {returncode}):", file=sys.stderr)
        for err in errors:
            print(f"       {err}", file=sys.stderr)
        print(f"[FAIL] Review full log at: {log_path}", file=sys.stderr)
        sys.exit(3)

    print(f"[PASS] R execution completed cleanly. Log archived at: {log_path}")

    csv_path = Path(args.metrics_csv)
    if not csv_path.exists():
        print(f"[WARN] Metrics CSV not produced at {csv_path}. Skipping ground-truth merge.")
        sys.exit(0)

    try:
        new_metrics = ingest_r_metrics_csv(csv_path)
        gt_path = Path(args.ground_truth)
        gt_hash = merge_into_ground_truth(new_metrics, gt_path)
        print(f"[SYNC] Merged {len(new_metrics)} metric(s) into {gt_path} (SHA-256: {gt_hash[:8]}).")
    except Exception as exc:
        print(f"[FAIL] Failed to ingest R metrics: {exc}", file=sys.stderr)
        sys.exit(4)


if __name__ == "__main__":
    main()
