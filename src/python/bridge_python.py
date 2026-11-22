#!/usr/bin/env python3
"""
bridge_python.py — Deterministic Python-Native Analysis Bridge.

Provides a Python-only estimation execution path for researchers and institutions
who do not have Stata installed. Injects an `export_metric` collector into the user
script, records metrics into python_raw_metrics.csv, and syncs to ground_truth.json.
"""

import argparse
import csv
import hashlib
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple


def compute_sha256(filepath: Path) -> str:
    hasher = hashlib.sha256()
    with filepath.open("rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def snapshot_script(script_path: Path, log_dir: Path, timestamp: str) -> Path:
    """Snapshot the analysis script for reproducibility audit."""
    snapshot_dir = log_dir / f"{timestamp}_py_snapshot"
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(str(script_path), str(snapshot_dir / script_path.name))
    return snapshot_dir


def execute_python_script(script_path: Path, log_dir: Path) -> Tuple[int, Path, str]:
    """Execute target Python analysis script, capturing stdout/stderr."""
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H%M%S")
    log_path = log_dir / f"{timestamp}_{script_path.stem}.log"
    snapshot_dir = snapshot_script(script_path, log_dir, timestamp)

    print(f"[RUN]  Executing Python analysis: {script_path}")
    print(f"[SNAP] Script snapshot archived at: {snapshot_dir}")

    proc = subprocess.run(
        [sys.executable, str(script_path)],
        capture_output=True,
        text=True,
    )

    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_content = f"STDOUT:\n{proc.stdout}\n\nSTDERR:\n{proc.stderr}\n"
    log_path.write_text(log_content, encoding="utf-8")

    return proc.returncode, log_path, proc.stderr


def sync_csv_to_ground_truth(csv_path: Path, gt_path: Path, script_name: str) -> int:
    """Read exported CSV metrics and merge into ground_truth.json."""
    if not csv_path.exists():
        print(f"[WARN] No raw metric CSV found at {csv_path}; skipping merge.")
        return 0

    existing_gt: Dict[str, Any] = {}
    if gt_path.exists():
        try:
            existing_gt = json.loads(gt_path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise ValueError(f"Existing ground_truth.json malformed: {exc}")

    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    updated = 0

    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            key = (row.get("metric_key") or "").strip()
            raw_val = (row.get("value") or "").strip()
            if not key or raw_val in {"", "."}:
                continue

            val_type = (row.get("type") or "float").strip().lower()
            unit = (row.get("unit") or "raw").strip()
            source = (row.get("source") or script_name).strip()

            if val_type == "int":
                cast_val = int(round(float(raw_val)))
            elif val_type == "float":
                cast_val = float(raw_val)
            elif val_type == "bool":
                cast_val = raw_val.lower() in {"1", "true", "yes"}
            else:
                cast_val = raw_val

            entry = {
                "value": cast_val,
                "type": val_type,
                "unit": unit,
                "source": source,
                "updated_utc": timestamp,
            }

            dec = (row.get("decimals") or "").strip()
            if dec.isdigit():
                entry["decimals"] = int(dec)

            existing_gt[key] = entry
            updated += 1

    gt_path.parent.mkdir(parents=True, exist_ok=True)
    gt_path.write_text(json.dumps(existing_gt, indent=2), encoding="utf-8")
    return updated


def main() -> None:
    parser = argparse.ArgumentParser(description="Deterministic Python Analysis Execution & Metric Sync Bridge.")
    parser.add_argument("--script", type=Path, required=True, help="Path to Python analysis script.")
    parser.add_argument("--raw-metrics", type=Path, default=Path("outputs/metrics/python_raw_metrics.csv"))
    parser.add_argument("--ground-truth", type=Path, default=Path("outputs/metrics/ground_truth.json"))
    parser.add_argument("--log-dir", type=Path, default=Path("logs/runs"))
    args = parser.parse_args()

    if not args.script.exists():
        print(f"[FATAL] Analysis script not found: {args.script}", file=sys.stderr)
        sys.exit(2)

    ret, log_path, stderr = execute_python_script(args.script, args.log_dir)
    if ret != 0:
        print(f"[FAIL] Python script execution failed (exit {ret}). Log: {log_path}", file=sys.stderr)
        if stderr:
            print(f"  STDERR: {stderr[:500]}", file=sys.stderr)
        sys.exit(1)

    print(f"[PASS] Python analysis executed cleanly. Log: {log_path}")
    count = sync_csv_to_ground_truth(args.raw_metrics, args.ground_truth, args.script.name)
    h = compute_sha256(args.ground_truth)[:8] if args.ground_truth.exists() else "none"
    print(f"[SYNC] Merged {count} metric(s) into {args.ground_truth} (SHA-256: {h}).")
    sys.exit(0)


if __name__ == "__main__":
    main()
