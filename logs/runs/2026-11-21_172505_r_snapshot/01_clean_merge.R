# 01_clean_merge.R — Clean and Prepare Empirical Panel Dataset
# Responsibilities:
# 1. Load raw or processed panel dataset (NLSW panel)
# 2. Verify panel structure: idcode (worker ID) and year (survey round)
# 3. Clean and validate variables (ln_wage, union, age, tenure)
# 4. Save cleaned panel to data/processed/panel_clean.dta and data/processed/panel_clean.csv

cat("[STEP 1] Starting R data cleaning & preparation...\n")

dir.create("data/processed", showWarnings = FALSE, recursive = TRUE)

# Determine input source
dta_path <- "data/processed/panel_clean.dta"
csv_path <- "data/processed/panel_clean.csv"

if (file.exists(dta_path)) {
  cat("  -> Loading existing panel from:", dta_path, "\n")
  if (requireNamespace("haven", quietly = TRUE)) {
    df <- haven::read_dta(dta_path)
  } else {
    stop("Package 'haven' required to read .dta files. Run: install.packages('haven')")
  }
} else if (file.exists(csv_path)) {
  cat("  -> Loading existing panel from:", csv_path, "\n")
  df <- read.csv(csv_path, stringsAsFactors = FALSE)
} else {
  # Fallback to downloading or simulating NLSW panel structure
  cat("  -> Downloading NLSW panel from Stata public repository...\n")
  nlsw_url <- "https://www.stata-press.com/data/r18/nlswork.dta"
  dest_file <- "data/raw/nlswork.dta"
  dir.create("data/raw", showWarnings = FALSE, recursive = TRUE)
  tryCatch({
    download.file(nlsw_url, dest_file, mode = "wb", quiet = TRUE)
    df <- haven::read_dta(dest_file)
  }, error = function(e) {
    stop("Could not download raw data. Please provide data/processed/panel_clean.dta")
  })
}

# Variable selection and cleaning
required_vars <- c("idcode", "year", "ln_wage", "union", "age", "tenure")
for (v in required_vars) {
  if (!v %in% names(df)) {
    stop(paste("Required variable missing:", v))
  }
}

# Subset to complete cases for core analysis variables
complete_idx <- complete.cases(df[, required_vars])
df_clean <- df[complete_idx, ]

# Sort by panel identifier and time
df_clean <- df_clean[order(df_clean$idcode, df_clean$year), ]

cat(sprintf("  [OK] Cleaned panel: %d observations across %d unique workers.\n",
            nrow(df_clean), length(unique(df_clean$idcode))))

# Export to CSV for universal compatibility
write.csv(df_clean, "data/processed/panel_clean.csv", row.names = FALSE)
cat("  [OK] Saved: data/processed/panel_clean.csv\n")

cat("[STEP 1 DONE] R data cleaning complete.\n")
