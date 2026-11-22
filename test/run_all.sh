#!/usr/bin/env bash
set -e

echo "=== VeriFlow test harness ==="

# 1. Doctor
make doctor

# 2. Estimate (auto‑selection)
make estimate

# 3. Figures
make figures

# 4. Verify
make verify

echo "All steps completed successfully."
