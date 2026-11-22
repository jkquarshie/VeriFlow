# AGENT INSTRUCTION: Model Inference Routing & Spend Discipline

This document defines how coding, extraction, and synthesis calls must be routed to optimize accuracy, speed, and inference cost.

---

## 1. Model Routing Matrix (`config/providers.json`)

To keep project execution costs 85–90% lower than proprietary frontier APIs, route routine tasks through DeepInfra:

| Pipeline Task | Recommended Model | Temperature | Reason & Strengths |
| :--- | :--- | :--- | :--- |
| **Stata .do & Python Bridges** | `Qwen/Qwen2.5-Coder-32B-Instruct` | `0.1` | Elite code generation, Stata syntax fidelity, low hallucination |
| **Literature Review & Zotero** | `deepseek-ai/DeepSeek-V3-0324` | `0.2` | Strong contextual reasoning, accurate citation grounding |
| **Report & Slide Drafting** | `deepseek-ai/DeepSeek-V3-0324` | `0.2` | High-coherence prose, obedient tag syntax formatting |
| **Log Parsing & Handoffs** | `meta-llama/Llama-3.3-70B-Instruct` | `0.1` | Ultra-fast extraction, markdown table formatting, JSON parsing |

---

## 2. Token & Context Window Discipline

1. **Never Dump Raw Datasets into Prompt Context:**
   * Do not paste `.dta`, large `.csv`, or multi-megabyte `.log` files into prompt contexts.
   * Use targeted shell tools (`head -n 20`, `tail -n 30`, `grep -E "r\([0-9]+\)"`) or summary statistics.
2. **Session Budget Guardrails:**
   * The default budget cap is **$1.50 USD per session** (`max_cost_per_session_usd` in `config/providers.json`).
   * Log LLM token consumption using `python3 src/python/cost_tracker.py`.
   * Run `make cost-report` to inspect running spend.
3. **Loop Pausing Rule:**
   * If a validation gate or Stata error fails **twice consecutively on the same issue**, STOP.
   * Document the root cause in `HANDOFF.md` and present the issue clearly rather than burning tokens in an automated retry loop.
