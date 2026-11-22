#!/usr/bin/env python3
"""
cost_tracker.py — DeepInfra / LLM API Token Spend & Session Budget Monitor.

Tracks tokens used across agent turns, checks against config/providers.json budget caps,
and prints actionable cost summaries to prevent unexpected API spending.
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict


PROVIDERS_CONFIG = Path("config/providers.json")
COST_LOG = Path("logs/session_cost.jsonl")


def load_providers_config() -> Dict[str, Any]:
    if not PROVIDERS_CONFIG.exists():
        return {}
    try:
        return json.loads(PROVIDERS_CONFIG.read_text(encoding="utf-8"))
    except Exception:
        return {}


def calculate_cost(model_id: str, input_tokens: int, output_tokens: int, cfg: Dict[str, Any]) -> float:
    """Calculate USD cost for a given model based on config/providers.json rates."""
    models_cfg = cfg.get("providers", {}).get("deepinfra", {}).get("models", {})
    rates = None
    for task_meta in models_cfg.values():
        if task_meta.get("id") == model_id:
            rates = task_meta
            break

    if not rates:
        # Default rough estimate: $0.10 / 1M in, $0.30 / 1M out
        in_rate = 0.10 / 1_000_000
        out_rate = 0.30 / 1_000_000
    else:
        in_rate = rates.get("input_cost_per_1m_usd", 0.10) / 1_000_000
        out_rate = rates.get("output_cost_per_1m_usd", 0.30) / 1_000_000

    return (input_tokens * in_rate) + (output_tokens * out_rate)


def log_entry(model: str, in_tok: int, out_tok: int, task: str) -> None:
    cfg = load_providers_config()
    cost_usd = calculate_cost(model, in_tok, out_tok, cfg)
    budget = cfg.get("budget_guardrails", {}).get("max_cost_per_session_usd", 1.50)

    entry = {
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "model": model,
        "task": task,
        "input_tokens": in_tok,
        "output_tokens": out_tok,
        "cost_usd": round(cost_usd, 6),
    }

    COST_LOG.parent.mkdir(parents=True, exist_ok=True)
    with COST_LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")

    # Read running total
    total_cost = 0.0
    for line in COST_LOG.read_text(encoding="utf-8").splitlines():
        if line.strip():
            total_cost += json.loads(line).get("cost_usd", 0.0)

    pct = (total_cost / budget) * 100
    print(f"[COST] Call: ${cost_usd:.4f} | Session Total: ${total_cost:.4f} / ${budget:.2f} ({pct:.1f}%)")


def print_report() -> None:
    if not COST_LOG.exists() or not COST_LOG.read_text(encoding="utf-8").strip():
        print("\n[COST] No API calls recorded in this session (logs/session_cost.jsonl is empty).\n")
        return

    cfg = load_providers_config()
    budget = cfg.get("budget_guardrails", {}).get("max_cost_per_session_usd", 1.50)

    entries = [json.loads(l) for l in COST_LOG.read_text(encoding="utf-8").splitlines() if l.strip()]

    total_in = sum(e.get("input_tokens", 0) for e in entries)
    total_out = sum(e.get("output_tokens", 0) for e in entries)
    total_cost = sum(e.get("cost_usd", 0.0) for e in entries)

    print("\n=========================================================================")
    print("  AGENTIC RESEARCH KIT — SESSION COST & TOKEN USAGE REPORT")
    print("=========================================================================")
    print(f"  Total API Calls:     {len(entries)}")
    print(f"  Input Tokens:        {total_in:,}")
    print(f"  Output Tokens:       {total_out:,}")
    print(f"  Total Tokens:        {total_in + total_out:,}")
    print(f"  Total Session Spend: ${total_cost:.4f} USD")
    print(f"  Session Budget Cap:  ${budget:.2f} USD")
    print(f"  Budget Utilized:     {(total_cost / budget) * 100:.1f}%\n")

    print(f"  {'TIMESTAMP':<20} | {'TASK':<20} | {'TOKENS':<12} | {'COST'}")
    print("  " + "-" * 62)
    for e in entries[-10:]:
        tok = f"{e.get('input_tokens',0)+e.get('output_tokens',0):,}"
        print(f"  {e.get('timestamp_utc',''):<20} | {e.get('task',''):<20} | {tok:<12} | ${e.get('cost_usd',0.0):.4f}")
    print("=========================================================================\n")


def reset_log() -> None:
    if COST_LOG.exists():
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        archived = COST_LOG.parent / f"session_cost_{timestamp}.jsonl"
        shutil.move(str(COST_LOG), str(archived))
        print(f"[COST] Session log archived to {archived} and reset.")
    else:
        print("[COST] No active session log to reset.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Session API spend and budget monitor.")
    parser.add_argument("--report", action="store_true", help="Print session spend report.")
    parser.add_argument("--reset", action="store_true", help="Archive and reset session cost log.")
    parser.add_argument("--log-call", type=str, help="JSON string with model, input_tokens, output_tokens, task.")
    args = parser.parse_args()

    if args.report:
        print_report()
        sys.exit(0)
    if args.reset:
        reset_log()
        sys.exit(0)
    if args.log_call:
        try:
            data = json.loads(args.log_call)
            log_entry(
                model=data.get("model", "unknown"),
                in_tok=int(data.get("input_tokens", 0)),
                out_tok=int(data.get("output_tokens", 0)),
                task=data.get("task", "general"),
            )
        except Exception as exc:
            print(f"[FAIL] Could not log cost entry: {exc}", file=sys.stderr)
            sys.exit(1)
        sys.exit(0)

    print_report()


if __name__ == "__main__":
    main()
