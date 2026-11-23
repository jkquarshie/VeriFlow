#!/usr/bin/env python3
"""
doctor.py — Pre-flight Environment Diagnostic for VeriFlow.

Verifies that all required system binaries, environment keys, Python libraries,
local Zotero desktop app, and directory structures are properly configured before
running analysis or compiling reports. Prints actionable copy-paste quick-fix commands.
"""

import argparse
import datetime
import os
import platform
import shutil
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib")

try:
    from zotero_local import find_local_zotero_db, list_local_collections
except ImportError:
    from src.python.zotero_local import find_local_zotero_db, list_local_collections


# ── Binary search lists ──────────────────────────────────────────────────────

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

COMMON_R_BINARIES = [
    "Rscript",
    "/opt/homebrew/bin/Rscript",
    "/usr/local/bin/Rscript",
    "/usr/bin/Rscript",
    "/Library/Frameworks/R.framework/Resources/bin/Rscript",
    r"C:\Program Files\R\R-4.3.0\bin\Rscript.exe",
]

REQUIRED_DIRS = [
    "data/raw",
    "data/interim",
    "data/processed",
    "outputs/metrics",
    "outputs/tables",
    "outputs/figures",
    "outputs/reports",
    "logs/runs",
    "logs/validation",
]

# Placeholder values that should NOT be treated as real credentials
_PLACEHOLDER_VALUES = {
    "",
    "your_deepinfra_key_here",
    "your_zotero_api_key_here",
    "your_numeric_user_or_group_id",
    "123456",
}


# ── Handlog helper ───────────────────────────────────────────────────────────

def _append_handlog(message: str) -> None:
    """Append a timestamped entry to .ag_handlog."""
    try:
        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(".ag_handlog", "a", encoding="utf-8") as f:
            f.write(f"[{ts}] {message}\n")
    except Exception:
        pass  # non-critical


# ── Individual checks ────────────────────────────────────────────────────────

def load_env(env_path: Path = Path(".env")) -> Dict[str, str]:
    env_vars: Dict[str, str] = {}
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env_vars[k.strip()] = v.strip().strip('"').strip("'")
    return env_vars


def check_python_version() -> Tuple[str, str, str]:
    ver = sys.version_info
    ver_str = f"{ver.major}.{ver.minor}.{ver.micro}"
    if ver.major == 3 and ver.minor >= 8:
        return "PASS", f"Python {ver_str}", "Meets requirement (>= 3.8)"
    return "FAIL", f"Python {ver_str}", "Requires Python 3.8 or higher"


def check_stata() -> Tuple[str, str, str]:
    env_bin = os.environ.get("STATA_BIN")
    candidates = [env_bin] if env_bin else []
    candidates.extend(COMMON_STATA_BINARIES)

    for cand in candidates:
        if not cand:
            continue
        try:
            resolved = shutil.which(cand) or (cand if Path(cand).exists() else None)
            if resolved:
                return "PASS", f"Stata Binary ({Path(resolved).name})", str(resolved)
        except (PermissionError, OSError):
            continue
    return "WARN", "Stata Binary", "Not found on PATH. (Required for Stata; optional if using 'make estimate-py')"


def check_r() -> Tuple[str, str, str]:
    env_bin = os.environ.get("R_BIN")
    candidates = [env_bin] if env_bin else []
    candidates.extend(COMMON_R_BINARIES)

    for cand in candidates:
        if not cand:
            continue
        try:
            resolved = shutil.which(cand) or (cand if Path(cand).exists() else None)
            if resolved:
                return "PASS", "Rscript Binary", str(resolved)
        except (PermissionError, OSError):
            continue
    return "WARN", "Rscript Binary", "Not found on PATH. (Required for R pipeline: 'make estimate-r')"


def check_pandoc() -> Tuple[str, str, str]:
    p = shutil.which("pandoc")
    if p:
        return "PASS", "Pandoc CLI", p
    return "WARN", "Pandoc CLI", "Not installed. (Required for Word .docx and Slide .pptx export)"


def check_pdf_engine() -> Tuple[str, str, str]:
    for engine in ["weasyprint", "typst", "pdflatex", "xelatex"]:
        p = shutil.which(engine)
        if p:
            return "PASS", f"PDF Engine ({engine})", p
    return "WARN", "PDF Engine", "None found. Install weasyprint (pip install weasyprint) for direct PDF compilation."


def check_zotero(env_vars: Dict[str, str], *, verbose: bool = False) -> Tuple[str, str, str]:
    """Check for Zotero local app or cloud API credentials.

    By default the full filesystem path of the local SQLite database is masked
    to '[REDACTED]' in the output to avoid leaking file locations on shared
    machines.  Pass ``verbose=True`` (via ``--verbose`` on the CLI) to show the
    full path.
    """
    # 1. Local App detection
    try:
        local_db = find_local_zotero_db()
        if local_db and local_db.exists():
            db_display = str(local_db) if verbose else "[REDACTED]"
            try:
                colls = list_local_collections(local_db)
                total = sum(c["item_count"] for c in colls)
                return (
                    "PASS",
                    "Zotero: Local App",
                    f"Detected ({local_db.name}, {len(colls)} colls, ~{total} items, Zero-Auth ready)"
                    if verbose
                    else f"Detected ({len(colls)} colls, ~{total} items, Zero-Auth ready)",
                )
            except Exception:
                return (
                    "PASS",
                    "Zotero: Local App",
                    f"Detected ({db_display}, Zero-Auth ready)",
                )
    except (PermissionError, OSError):
        pass

    # 2. Cloud credentials in .env
    z_key = env_vars.get("ZOTERO_API_KEY", "")
    z_id = env_vars.get("ZOTERO_LIBRARY_ID", "")
    if z_key and z_id and z_key not in _PLACEHOLDER_VALUES and z_id not in _PLACEHOLDER_VALUES:
        return "PASS", "Zotero: Cloud API v3", f"Configured (Library ID: {z_id})"

    return "WARN", "Zotero Integration", "Neither local app database nor cloud API keys configured."


def check_env_file() -> Tuple[List[Tuple[str, str, str]], Dict[str, str]]:
    results: List[Tuple[str, str, str]] = []
    env_path = Path(".env")
    if not env_path.exists():
        results.append(("FAIL", ".env File", "Missing. Run 'make init' or 'make setup' to create."))
        return results, {}

    env_vars = load_env(env_path)
    results.append(("PASS", ".env File", "Found"))

    # DeepInfra
    di_key = env_vars.get("DEEPINFRA_API_KEY", "")
    if not di_key or di_key in _PLACEHOLDER_VALUES:
        results.append(("WARN", "DEEPINFRA_API_KEY", "Not set or placeholder. Required for low-cost agent routing."))
    else:
        results.append(("PASS", "DEEPINFRA_API_KEY", f"Configured ({di_key[:6]}...)"))
        # 1.4 — Audit log that a real credential was loaded
        _append_handlog("⚙️  doctor.py loaded DEEPINFRA_API_KEY from .env")

    # Zotero API key (audit only — the check itself is in check_zotero)
    z_key = env_vars.get("ZOTERO_API_KEY", "")
    if z_key and z_key not in _PLACEHOLDER_VALUES:
        _append_handlog("⚙️  doctor.py loaded ZOTERO_API_KEY from .env")

    return results, env_vars


def check_python_packages() -> Tuple[List[Tuple[str, str, str]], List[str]]:
    results: List[Tuple[str, str, str]] = []
    missing_core: List[str] = []
    packages = [
        ("pandas", "Core data manipulation"),
        ("numpy", "Numerical computing"),
        ("matplotlib", "Figures & coefficient plots"),
    ]
    for pkg, purpose in packages:
        try:
            mod = __import__(pkg)
            results.append(("PASS", f"Python: {pkg}", f"v{getattr(mod, '__version__', 'installed')}"))
        except ImportError:
            results.append(("FAIL", f"Python: {pkg}", f"Missing. ({purpose})"))
            missing_core.append(pkg)
    return results, missing_core


def check_directories() -> Tuple[str, str, str]:
    missing = [d for d in REQUIRED_DIRS if not Path(d).exists()]
    if not missing:
        return "PASS", "Repository Directories", f"All {len(REQUIRED_DIRS)} required folders exist"
    return "FAIL", "Repository Directories", f"Missing {len(missing)} folders: {', '.join(missing[:3])}. Run 'make setup'."


# ── Quick‑fix suggestions ────────────────────────────────────────────────────

def get_quick_fixes(checks: List[Tuple[str, str, str]], missing_core: List[str]) -> List[str]:
    fixes: List[str] = []
    system = platform.system()

    if missing_core:
        fixes.append(f"Install required Python packages:\n       {sys.executable} -m pip install -r requirements.txt")

    for status, item, _ in checks:
        if status in {"FAIL", "WARN"}:
            if "Pandoc" in item:
                if system == "Darwin":
                    fixes.append("Install Pandoc on macOS:\n       brew install pandoc")
                elif system == "Linux":
                    fixes.append("Install Pandoc on Linux:\n       sudo apt-get install -y pandoc")
                elif system == "Windows":
                    fixes.append("Install Pandoc on Windows:\n       winget install JohnMacFarlane.Pandoc")
            elif "Rscript" in item:
                if system == "Darwin":
                    fixes.append("Install R on macOS:\n       brew install --cask r")
                elif system == "Linux":
                    fixes.append("Install R on Linux:\n       sudo apt-get install -y r-base")
                elif system == "Windows":
                    fixes.append("Install R on Windows:\n       winget install RProject.R")
            elif "PDF Engine" in item:
                fixes.append(f"Install WeasyPrint for direct PDF compilation:\n       {sys.executable} -m pip install weasyprint")
            elif "Zotero" in item:
                fixes.append("Install Zotero desktop app for Zero-Auth local literature review:\n       https://www.zotero.org/download")
            elif "DEEPINFRA" in item:
                fixes.append("Set DeepInfra API key in .env for affordable open-weight LLMs:\n       https://deepinfra.com")

    return fixes


# ── Engine auto‑selection ────────────────────────────────────────────────────

def write_default_engine(statuses: List[Tuple[str, str, str]]) -> None:
    """Determine preferred engine and write to .engine sentinel file.
    Preference order: Stata > R > Python.
    """
    engine = "python"
    # Check for Stata Binary PASS
    for status, item, _ in statuses:
        if "Stata Binary" in item and status == "PASS":
            engine = "stata"
            break
    else:
        # If no Stata, check Rscript Binary
        for status, item, _ in statuses:
            if "Rscript Binary" in item and status == "PASS":
                engine = "r"
                break
    try:
        Path(".engine").write_text(engine + "\n")
        _append_handlog(f"⚙️  doctor.py auto-selected engine: {engine}")
    except Exception as e:
        print(f"⚠️  WARN | Engine sentinel write failed: {e}")


# ── Main ─────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="VeriFlow pre-flight environment diagnostic")
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Show full filesystem paths (e.g. Zotero database location)",
    )
    args = parser.parse_args()

    print("\n=========================================================================")
    print("  VERIFLOW — PRE-FLIGHT ENVIRONMENT DIAGNOSTIC")
    print("=========================================================================\n")

    checks: List[Tuple[str, str, str]] = []
    checks.append(check_python_version())
    checks.append(check_directories())
    checks.append(check_stata())
    checks.append(check_r())
    checks.append(check_pandoc())
    checks.append(check_pdf_engine())

    env_checks, env_vars = check_env_file()
    checks.extend(env_checks)

    checks.append(check_zotero(env_vars, verbose=args.verbose))

    pkg_checks, missing_core = check_python_packages()
    checks.extend(pkg_checks)

    icons = {"PASS": "✅ PASS", "WARN": "⚠️  WARN", "FAIL": "❌ FAIL"}
    has_fail = False

    print(f" {'STATUS':<9} | {'CHECK':<28} | {'DETAILS'}")
    print("-" * 75)
    for status, item, details in checks:
        if status == "FAIL":
            has_fail = True
        print(f" {icons[status]:<9} | {item:<28} | {details}")

    print("-" * 75)

    fixes = get_quick_fixes(checks, missing_core)
    if fixes:
        print("\n 💡 QUICK FIX: COPY & PASTE COMMANDS")
        print(" " + "-" * 73)
        for idx, fix in enumerate(fixes, start=1):
            print(f"   [{idx}] {fix}")
        print(" " + "-" * 73)
        print("   👉 Or run the interactive setup wizard: make init (or make wizard)")

    # Write engine sentinel based on detected binaries
    write_default_engine(checks)

    if has_fail:
        print("\n[RESULT] ❌ Some critical checks failed. Resolve the FAIL items above before proceeding.\n")
        sys.exit(1)
    else:
        print("\n[RESULT] ✅ Environment check complete. System is ready for research & report execution.\n")
        sys.exit(0)


if __name__ == "__main__":
    main()
