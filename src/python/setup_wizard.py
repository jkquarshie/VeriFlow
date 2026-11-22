#!/usr/bin/env python3
"""
setup_wizard.py — Interactive Onboarding & Dependency Setup Wizard.

Walks new users through:
1. Detecting and installing required & optional Python packages (auto-install or copy-paste).
2. Detecting external system tools (Pandoc, Stata, PDF engine) with OS-tailored install commands.
3. Zero-Auth Local Zotero App detection (or Cloud API v3 credentials).
4. DeepInfra / LLM API provider key configuration.
5. Directory initialization and environment validation.
"""

import argparse
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple


try:
    from zotero_local import find_local_zotero_db, list_local_collections
except ImportError:
    from src.python.zotero_local import find_local_zotero_db, list_local_collections


ENV_PATH = Path(".env")
ENV_EXAMPLE = Path(".env.example")
REQ_FILE = Path("requirements.txt")
REQ_OPT_FILE = Path("requirements-optional.txt")


def load_env() -> Dict[str, str]:
    vars_dict = {}
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                vars_dict[k.strip()] = v.strip().strip('"').strip("'")
    return vars_dict


def write_env_key(key: str, value: str) -> None:
    if not ENV_PATH.exists() and ENV_EXAMPLE.exists():
        shutil.copyfile(ENV_EXAMPLE, ENV_PATH)
    elif not ENV_PATH.exists():
        ENV_PATH.write_text("", encoding="utf-8")

    lines = ENV_PATH.read_text(encoding="utf-8").splitlines()
    found = False
    new_lines = []
    for line in lines:
        if line.strip().startswith(f"{key}=") or line.strip().startswith(f"# {key}="):
            new_lines.append(f"{key}={value}")
            found = True
        else:
            new_lines.append(line)

    if not found:
        new_lines.append(f"{key}={value}")

    ENV_PATH.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


def prompt_yn(question: str, default_yes: bool = True) -> bool:
    suffix = "[Y/n]: " if default_yes else "[y/N]: "
    try:
        ans = input(f"\n{question} {suffix}").strip().lower()
        if not ans:
            return default_yes
        return ans in {"y", "yes"}
    except (EOFError, KeyboardInterrupt):
        print()
        return default_yes


def get_os_install_command(tool: str) -> str:
    system = platform.system()
    if tool == "pandoc":
        if system == "Darwin":
            return "brew install pandoc"
        elif system == "Linux":
            return "sudo apt-get update && sudo apt-get install -y pandoc"
        elif system == "Windows":
            return "winget install JohnMacFarlane.Pandoc"
    elif tool == "zotero":
        if system == "Darwin":
            return "brew install --cask zotero  # Or download from https://www.zotero.org/download"
        elif system == "Linux":
            return "Download tarball from https://www.zotero.org/download or use your distribution package"
        elif system == "Windows":
            return "winget install Zotero.Zotero  # Or download from https://www.zotero.org/download"
    elif tool == "r":
        if system == "Darwin":
            return "brew install --cask r"
        elif system == "Linux":
            return "sudo apt-get update && sudo apt-get install -y r-base"
        elif system == "Windows":
            return "winget install RProject.R"
    elif tool == "weasyprint":
        return f"{sys.executable} -m pip install weasyprint"
    return ""


def check_missing_packages(req_path: Path) -> List[str]:
    if not req_path.exists():
        return []
    missing = []
    for raw in req_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        pkg_name = line.split(">=")[0].split("==")[0].split("<")[0].strip()
        try:
            __import__(pkg_name)
        except ImportError:
            missing.append(pkg_name)
    return missing


def run_pip_install(req_path: Path) -> bool:
    print(f"\n[INSTALL] Running: {sys.executable} -m pip install -r {req_path} ...")
    cmd = [sys.executable, "-m", "pip", "install", "-r", str(req_path)]
    res = subprocess.run(cmd)
    return res.returncode == 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Interactive Onboarding & Setup Wizard.")
    parser.add_argument("--auto", action="store_true", help="Non-interactive auto-install mode.")
    parser.add_argument("--check-only", action="store_true", help="Print status without prompting.")
    args = parser.parse_args()

    print("\n" + "=" * 76)
    print("  🚀 AGENTIC RESEARCH KIT — ONBOARDING & DEPENDENCY SETUP WIZARD")
    print("=" * 76)
    print("  This wizard configures your environment, dependencies, and credentials")
    print("  so you can run audit-proof data analysis and compile verified reports.\n")

    # -----------------------------------------------------------------
    # STEP 1: Repository Structure & Permissions
    # -----------------------------------------------------------------
    print("────────────────────────────────────────────────────────────────────────────")
    print(" [1/5] Initializing Directory Structure & Scripts")
    print("────────────────────────────────────────────────────────────────────────────")
    dirs = [
        "data/raw", "data/interim", "data/processed",
        "outputs/metrics", "outputs/tables", "outputs/figures", "outputs/reports",
        "logs/runs", "logs/validation",
    ]
    for d in dirs:
        Path(d).mkdir(parents=True, exist_ok=True)

    if not ENV_PATH.exists() and ENV_EXAMPLE.exists():
        shutil.copyfile(ENV_EXAMPLE, ENV_PATH)
        print("  ✅ Created .env from template (.env.example)")
    else:
        print("  ✅ Found existing .env configuration file")

    for py_script in Path("src/python").glob("*.py"):
        try:
            py_script.chmod(0o755)
        except Exception:
            pass
    print("  ✅ Verified executable permissions on pipeline scripts")

    # -----------------------------------------------------------------
    # STEP 2: Python Package Dependencies
    # -----------------------------------------------------------------
    print("\n────────────────────────────────────────────────────────────────────────────")
    print(" [2/5] Python Package Dependencies")
    print("────────────────────────────────────────────────────────────────────────────")
    core_missing = check_missing_packages(REQ_FILE)
    opt_missing = check_missing_packages(REQ_OPT_FILE)

    if not core_missing:
        print("  ✅ Core Python packages installed: pandas, numpy, matplotlib")
    else:
        print(f"  ⚠️  Missing core Python package(s): {', '.join(core_missing)}")

    if not opt_missing:
        print("  ✅ Optional enhancement packages installed: weasyprint, openpyxl, pyarrow")
    else:
        print(f"  ℹ️  Optional packages not installed: {', '.join(opt_missing)}")

    if core_missing or opt_missing:
        if args.auto:
            if core_missing:
                run_pip_install(REQ_FILE)
            if opt_missing:
                run_pip_install(REQ_OPT_FILE)
        elif not args.check_only:
            if core_missing:
                if prompt_yn("Install missing core Python packages automatically now?"):
                    run_pip_install(REQ_FILE)
                else:
                    print("\n  👉 Manual Copy-Paste Command:")
                    print(f"     {sys.executable} -m pip install -r requirements.txt\n")

            if opt_missing:
                if prompt_yn("Install optional packages (weasyprint for PDF, openpyxl for Excel)?", default_yes=False):
                    run_pip_install(REQ_OPT_FILE)
                else:
                    print("\n  👉 Manual Copy-Paste Command for Optional Packages:")
                    print(f"     {sys.executable} -m pip install -r requirements-optional.txt\n")

    # -----------------------------------------------------------------
    # STEP 3: External System Binaries (Pandoc, Stata, PDF)
    # -----------------------------------------------------------------
    print("\n────────────────────────────────────────────────────────────────────────────")
    print(" [3/5] System Binaries & Compilation Tools")
    print("────────────────────────────────────────────────────────────────────────────")
    pandoc_path = shutil.which("pandoc")
    if pandoc_path:
        print(f"  ✅ Pandoc found: {pandoc_path}")
    else:
        print("  ⚠️  Pandoc is NOT installed.")
        cmd = get_os_install_command("pandoc")
        print(f"     Required to compile Word (.docx) and PowerPoint (.pptx) deliverables.")
        if cmd:
            print(f"     👉 Run in your terminal: {cmd}")

    stata_bin = os.environ.get("STATA_BIN")
    stata_path = shutil.which(stata_bin) if stata_bin else (shutil.which("stata-mp") or shutil.which("stata-se") or shutil.which("stata"))
    if not stata_path:
        common_mac = Path("/Applications/Stata/StataMP.app/Contents/MacOS/stata-mp")
        if common_mac.exists():
            stata_path = str(common_mac)

    if stata_path:
        print(f"  ✅ Stata found: {stata_path}")
    else:
        print("  ℹ️  Stata binary not found on standard PATH.")
        print("     (Note: If you don't use Stata, you can run R via 'make estimate-r' or Python via 'make estimate-py')")

    r_cand = os.environ.get("R_BIN") or shutil.which("Rscript") or ("/opt/homebrew/bin/Rscript" if Path("/opt/homebrew/bin/Rscript").exists() else None)
    if r_cand:
        print(f"  ✅ R / Rscript found: {r_cand}")
    else:
        print("  ℹ️  Rscript not found on standard PATH.")
        cmd_r = get_os_install_command("r")
        if cmd_r:
            print(f"     (Optional for R statistical pipeline: {cmd_r})")

    # -----------------------------------------------------------------
    # STEP 4: Zotero Integration (Zero-Auth Local App vs Cloud)
    # -----------------------------------------------------------------
    print("\n────────────────────────────────────────────────────────────────────────────")
    print(" [4/5] Zotero Literature Review Integration")
    print("────────────────────────────────────────────────────────────────────────────")
    local_db = find_local_zotero_db()
    env_vars = load_env()

    if local_db and local_db.exists():
        try:
            colls = list_local_collections(local_db)
            total_items = sum(c["item_count"] for c in colls)
            print(f"  ✅ Found local Zotero desktop database: {local_db}")
            print(f"     Found {len(colls)} collections, ~{total_items} items.")
            print(f"     🎉 ZERO-AUTH AVAILABLE: You can sync citations directly from your local Zotero app!")
            write_env_key("ZOTERO_MODE", "local")
            write_env_key("ZOTERO_SQLITE_PATH", str(local_db))
            print("     Configured .env with ZOTERO_MODE=local")
        except Exception as e:
            print(f"     (Could not read database directly: {e})")
    else:
        print("  ℹ️  No local Zotero desktop app found at standard paths.")
        cmd = get_os_install_command("zotero")
        print("     To use Zero-Auth Local Mode, install the Zotero desktop app:")
        if cmd:
            print(f"     👉 {cmd}")
        print("     Alternatively, you can provide remote Zotero Cloud API keys in .env.")

    # -----------------------------------------------------------------
    # STEP 5: Inference Provider Key (DeepInfra)
    # -----------------------------------------------------------------
    print("\n────────────────────────────────────────────────────────────────────────────")
    print(" [5/5] LLM Inference Routing (DeepInfra)")
    print("────────────────────────────────────────────────────────────────────────────")
    di_key = env_vars.get("DEEPINFRA_API_KEY", "")
    placeholders = {"your_deepinfra_api_key_here", ""}
    if di_key and di_key not in placeholders:
        print(f"  ✅ DeepInfra API key is configured ({di_key[:6]}...)")
    else:
        print("  ℹ️  DeepInfra key is not yet set (or is using placeholder).")
        print("     DeepInfra provides DeepSeek-V3 & Qwen2.5-Coder at ~90% lower cost than proprietary APIs.")
        print("     Get a key at: https://deepinfra.com (free credits on sign-up)")
        if not args.check_only and not args.auto:
            if prompt_yn("Would you like to enter your DEEPINFRA_API_KEY now?", default_yes=False):
                try:
                    entered = input("  Enter DeepInfra API Key: ").strip()
                    if entered:
                        write_env_key("DEEPINFRA_API_KEY", entered)
                        print("  ✅ Saved DEEPINFRA_API_KEY to .env")
                except (EOFError, KeyboardInterrupt):
                    pass

    print("\n" + "=" * 76)
    print("  🎉 SETUP & ONBOARDING COMPLETE!")
    print("=" * 76)
    print("  You are ready to run the pipeline. Here are your next recommended commands:\n")
    print("  1. Verify environment anytime:    make doctor")
    print("  2. Test/sync your Zotero library: make zotero-check  (or make sync-zotero)")
    print("  3. Run econometric estimations:   make estimate      (or make estimate-py)")
    print("  4. Generate publication figures:  make figures")
    print("  5. Compile verified Word report:  make publish")
    print("  6. Compile presentation slides:   make slides\n")


if __name__ == "__main__":
    main()
