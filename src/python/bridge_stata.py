#!/usr/bin/env python3
"""
bridge_stata.py — Deterministic Stata-to-Python Execution & Metric Export Bridge.

Responsibilities:
1. Locate the Stata binary automatically (or via STATA_BIN env var) across macOS, Linux, and Windows.
2. Execute a target .do file in headless batch mode and archive the timestamped .log file.
3. Scan the Stata log deterministically for any Stata error codes (e.g., r(198);, r(111);).
4. Ingest structured CSV/JSON metric exports written by Stata and merge them safely into
   outputs/metrics/ground_truth.json with SHA-256 provenance tracking.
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


STATA_ERROR_PATTERN = re.compile(r"^r\((\d+)\);\s*$")

COMMON_STATA_BINARIES = [
    "stata-mp",
    "stata-se",
    "stata",
    "/Applications/Stata/StataMP.app/Contents/MacOS/stata-mp",
    "/Applications/Stata/StataSE.app/Contents/MacOS/stata-se",
    "/Applications/Stata/StataBE.app/Contents/MacOS/stata-be",
    "/usr/local/stata18/stata-mp",
    "/usr/local/stata18/stata-se",
    r"C:\Program Files\Stata18\StataMP-64.exe",
    r"C:\Program Files\Stata18\StataSE-64.exe",
]


def resolve_stata_binary(explicit_bin: Optional[str] = None) -> str:
    """Resolve the Stata executable path from CLI arg, env var, or standard system locations."""
    candidates = []
    if explicit_bin:
        candidates.append(explicit_bin)
    env_bin = os.environ.get("STATA_BIN")
    if env_bin:
        candidates.append(env_bin)
    candidates.extend(COMMON_STATA_BINARIES)

    for candidate in candidates:
        resolved = shutil.which(candidate) or (candidate if Path(candidate).exists() else None)
        if resolved:
            return str(resolved)

    raise FileNotFoundError(
        "Could not locate Stata executable. Set STATA_BIN in .env or pass --stata-bin."
    )


def compute_sha256(filepath: Path) -> str:
    """Return full SHA-256 hex digest of a file."""
    hasher = hashlib.sha256()
    with filepath.open("rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def scan_stata_log_for_errors(log_path: Path) -> List[Dict[str, Any]]:
    """Parse a Stata batch .log file and return all detected r(XXX); errors with context."""
    if not log_path.exists():
        return [{"line": 0, "code": "MISSING_LOG", "context": f"Expected log missing: {log_path}"}]

    lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    errors: List[Dict[str, Any]] = []

    for idx, line in enumerate(lines, start=1):
        match = STATA_ERROR_PATTERN.match(line.strip())
        if match:
            code = match.group(1)
            start_ctx = max(0, idx - 4)
            end_ctx = min(len(lines), idx + 1)
            snippet = " | ".join(l.strip() for l in lines[start_ctx:end_ctx] if l.strip())
            errors.append(
                {
                    "line": idx,
                    "code": f"r({code})",
                    "context": snippet,
                }
            )
    return errors


def snapshot_do_files(src_stata_dir: Path, log_dir: Path, timestamp: str) -> Path:
    """Archive all .do files in src/stata/ at time of execution for reproducibility audit."""
    snapshot_dir = log_dir / f"{timestamp}_code_snapshot"
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    for do_file in sorted(src_stata_dir.glob("*.do")):
        shutil.copy2(str(do_file), str(snapshot_dir / do_file.name))
    return snapshot_dir


def execute_do_file(
    do_file: Path,
    stata_bin: str,
    log_dir: Path,
    project_root: Path,
) -> Tuple[int, Path, List[Dict[str, Any]], Path]:
    """Run Stata in batch mode, archive the log file, snapshot do-files, and inspect for errors."""
    if not do_file.exists():
        raise FileNotFoundError(f"Target do-file not found: {do_file}")

    log_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H%M%S")
    archived_log = log_dir / f"{timestamp}_{do_file.stem}.log"

    # Snapshot all do-files for reproducibility audit
    stata_src_dir = project_root / "src" / "stata"
    snapshot_dir = snapshot_do_files(stata_src_dir, log_dir, timestamp)
    print(f"[SNAP] Do-file snapshot archived at: {snapshot_dir}")

    default_stata_log = project_root / f"{do_file.stem}.log"
    if default_stata_log.exists():
        default_stata_log.unlink()

    flag = "/e" if os.name == "nt" else "-b"
    cmd = [stata_bin, flag, "do", f'"{do_file.resolve()}"']

    print(f"[RUN]  Executing Stata batch: {' '.join(cmd)}")
    proc = subprocess.run(
        cmd,
        cwd=str(project_root.resolve()),
        capture_output=True,
        text=True,
    )

    if default_stata_log.exists():
        shutil.move(str(default_stata_log), str(archived_log))
    else:
        archived_log.write_text(
            f"STDOUT:\n{proc.stdout}\n\nSTDERR:\n{proc.stderr}\n",
            encoding="utf-8",
        )

    stata_errors = scan_stata_log_for_errors(archived_log)
    if proc.returncode != 0 and not stata_errors:
        stata_errors.append(
            {
                "line": 0,
                "code": f"EXIT_{proc.returncode}",
                "context": proc.stderr.strip() or "Non-zero Stata process exit code.",
            }
        )

    return proc.returncode, archived_log, stata_errors, snapshot_dir


def cast_metric_value(raw_val: str, val_type: str) -> Any:
    """Cast string value exported from Stata CSV into strict Python JSON type."""
    cleaned = raw_val.strip()
    if val_type == "int":
        return int(round(float(cleaned)))
    if val_type == "float":
        return float(cleaned)
    if val_type == "bool":
        return cleaned.lower() in {"1", "true", "yes"}
    return cleaned


def sync_metrics_to_ground_truth(
    raw_csv_path: Path,
    ground_truth_path: Path,
    do_file: Path,
) -> int:
    """Read Stata-exported CSV metrics and merge them into outputs/metrics/ground_truth.json."""
    if not raw_csv_path.exists():
        print(f"[WARN] No raw Stata metric CSV found at {raw_csv_path}; skipping JSON merge.")
        return 0

    existing_gt: Dict[str, Any] = {}
    if ground_truth_path.exists():
        try:
            existing_gt = json.loads(ground_truth_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Existing ground_truth.json is malformed: {exc}") from exc

    updated_count = 0
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    with raw_csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        required_cols = {"metric_key", "value"}
        if not reader.fieldnames or not required_cols.issubset(set(reader.fieldnames)):
            raise ValueError(
                f"Stata metric CSV {raw_csv_path} must contain at least columns: {required_cols}"
            )

        for row in reader:
            key = (row.get("metric_key") or "").strip()
            raw_val = (row.get("value") or "").strip()
            if not key or raw_val in {"", "."}:
                continue

            val_type = (row.get("type") or "float").strip().lower()
            unit = (row.get("unit") or "raw").strip()
            source = (row.get("source") or do_file.name).strip()

            entry: Dict[str, Any] = {
                "value": cast_metric_value(raw_val, val_type),
                "type": val_type,
                "unit": unit,
                "source": source,
                "updated_utc": timestamp,
            }

            decimals_raw = (row.get("decimals") or "").strip()
            if decimals_raw.isdigit():
                entry["decimals"] = int(decimals_raw)

            existing_gt[key] = entry
            updated_count += 1

    ground_truth_path.parent.mkdir(parents=True, exist_ok=True)
    ground_truth_path.write_text(json.dumps(existing_gt, indent=2), encoding="utf-8")
    return updated_count


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Execute Stata batch do-files, verify logs, and export ground_truth.json."
    )
    parser.add_argument(
        "--do-file",
        type=Path,
        default=Path("src/stata/00_master.do"),
        help="Path to Stata .do script to execute.",
    )
    parser.add_argument(
        "--stata-bin",
        type=str,
        default=None,
        help="Explicit path to Stata executable (overrides STATA_BIN env var).",
    )
    parser.add_argument(
        "--raw-metrics",
        type=Path,
        default=Path("outputs/metrics/stata_raw_metrics.csv"),
        help="CSV file written by Stata containing metric_key,value,type,decimals,unit,source.",
    )
    parser.add_argument(
        "--ground-truth",
        type=Path,
        default=Path("outputs/metrics/ground_truth.json"),
        help="Canonical JSON output path consumed by validate_report.py.",
    )
    parser.add_argument(
        "--log-dir",
        type=Path,
        default=Path("logs/runs"),
        help="Directory where timestamped Stata .log files are archived.",
    )
    parser.add_argument(
        "--skip-stata",
        action="store_true",
        help="Skip Stata execution and only sync existing raw CSV metrics into ground_truth.json.",
    )

    args = parser.parse_args()
    project_root = Path.cwd()

    try:
        if not args.skip_stata:
            stata_bin = resolve_stata_binary(args.stata_bin)
            _, archived_log, stata_errors, snapshot_dir = execute_do_file(
                do_file=args.do_file,
                stata_bin=stata_bin,
                log_dir=args.log_dir,
                project_root=project_root,
            )

            if stata_errors:
                print(
                    f"[FAIL] Stata execution failed with {len(stata_errors)} error(s). "
                    f"Log archived at: {archived_log}",
                    file=sys.stderr,
                )
                for err in stata_errors:
                    print(
                        f"  - Line {err['line']} [{err['code']}]: {err['context']}",
                        file=sys.stderr,
                    )
                sys.exit(1)

            print(f"[PASS] Stata completed cleanly. Log archived at: {archived_log}")

        count = sync_metrics_to_ground_truth(
            raw_csv_path=args.raw_metrics,
            ground_truth_path=args.ground_truth,
            do_file=args.do_file,
        )
        gt_hash = compute_sha256(args.ground_truth)[:8] if args.ground_truth.exists() else "none"
        print(
            f"[SYNC] Merged {count} metric(s) into {args.ground_truth} (SHA-256: {gt_hash})."
        )
        sys.exit(0)

    except Exception as exc:
        print(f"[FATAL] bridge_stata.py aborted: {exc}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
