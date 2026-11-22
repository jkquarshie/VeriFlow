# 00_master.R — Master Execution Script for R Analysis Pipeline
# Usage:
#   Rscript src/r/00_master.R
#
# Sequential pipeline:
# 1. 01_clean_merge.R -> Prepares cleaned panel dataset
# 2. 02_estimations.R -> Estimates fixed-effects model and exports metrics

cat("=========================================================================\n")
cat("  AGENTIC RESEARCH KIT — R STATISTICAL ANALYSIS PIPELINE\n")
cat("=========================================================================\n\n")

# Run Step 1
source("src/r/01_clean_merge.R")

cat("\n")

# Run Step 2
source("src/r/02_estimations.R")

cat("\n=========================================================================\n")
cat("  [PASS] R Pipeline executed successfully.\n")
cat("=========================================================================\n")
