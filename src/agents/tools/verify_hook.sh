#!/usr/bin/env bash
# verify_hook.sh — Deterministic Post-Generation Verification Hook for CLI Agents
set -euo pipefail

MODIFIED_FILE="${1:-outputs/reports/draft_report.md}"
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
cd "$PROJECT_ROOT"

if [[ -f ".env" ]]; then
    set -a
    # shellcheck disable=SC1091
    source .env
    set +a
fi

echo "[HOOK] Inspecting modified artifact: $MODIFIED_FILE"

if [[ "$MODIFIED_FILE" == *.do ]]; then
    echo "[HOOK] Stata script detected. Running bridge_stata.py..."
    if ! python3 src/python/bridge_stata.py --do-file "$MODIFIED_FILE"; then
        echo "" >&2
        echo "=================================================================" >&2
        echo "[AGENT ACTION REQUIRED] Stata execution failed." >&2
        echo "Inspect the archived .log file in logs/runs/ above, fix the Stata" >&2
        echo "syntax/variable error in $MODIFIED_FILE, and re-run." >&2
        echo "=================================================================" >&2
        exit 1
    fi
    echo "[HOOK] Stata execution and ground_truth.json sync PASSED."
    exit 0
fi

if [[ "$MODIFIED_FILE" == *"draft_report.md"* || "$MODIFIED_FILE" == outputs/reports/*.md ]]; then
    if [[ "$MODIFIED_FILE" == *"FINAL_VERIFIED.md"* ]]; then
        exit 0
    fi

    echo "[HOOK] Draft report detected. Running validate_report.py audit gate..."
    if ! python3 src/python/validate_report.py         --draft "$MODIFIED_FILE"         --ground-truth "outputs/metrics/ground_truth.json"         --zotero "config/zotero_collections.json"         --output "outputs/reports/FINAL_VERIFIED.md"; then
        echo "" >&2
        echo "=================================================================" >&2
        echo "[AGENT ACTION REQUIRED] Report verification FAILED." >&2
        echo "Fix every discrepancy listed above in $MODIFIED_FILE:" >&2
        echo "  1. Ensure all numbers match outputs/metrics/ground_truth.json" >&2
        echo "     using exact {{value|metric_key}} syntax." >&2
        echo "  2. Wrap or remove any untagged orphan numbers in prose." >&2
        echo "  3. Ensure every [@citekey] exists in config/zotero_collections.json." >&2
        echo "=================================================================" >&2
        exit 1
    fi
    echo "[HOOK] Report verification PASSED -> outputs/reports/FINAL_VERIFIED.md updated."
    exit 0
fi

echo "[HOOK] No verification rule triggered for $MODIFIED_FILE."
exit 0
