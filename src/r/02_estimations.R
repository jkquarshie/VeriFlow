# 02_estimations.R — Empirical Fixed-Effects Estimations & Metric Export
# Responsibilities:
# 1. Estimate two-way fixed effects panel regression:
#    ln_wage ~ union + age + tenure + i.year | i.idcode
# 2. Compute cluster-robust standard errors clustered at the worker level (idcode)
# 3. Export headline metrics to outputs/metrics/r_raw_metrics.csv

cat("[STEP 2] Running R empirical estimations...\n")

dir.create("outputs/metrics", showWarnings = FALSE, recursive = TRUE)

# 1. Load data
data_dta <- "data/processed/panel_clean.dta"
data_csv <- "data/processed/panel_clean.csv"

if (file.exists(data_dta) && requireNamespace("haven", quietly = TRUE)) {
  df <- haven::read_dta(data_dta)
} else if (file.exists(data_csv)) {
  df <- read.csv(data_csv, stringsAsFactors = FALSE)
} else {
  stop("Cleaned panel data not found. Run 01_clean_merge.R first.")
}

# 2. Filter complete cases
analysis_vars <- c("ln_wage", "union", "age", "tenure", "year", "idcode")
df <- df[complete.cases(df[, analysis_vars]), ]

N_obs <- nrow(df)
N_ind <- length(unique(df$idcode))
id <- df$idcode

# 3. Two-Way Fixed Effects Estimation (Within-Transformation)
years <- sort(unique(df$year))
# One-hot encode year dummies (excluding baseline year)
for (y in years[-1]) {
  df[[paste0("year_", y)]] <- as.numeric(df$year == y)
}

x_cols <- c("union", "age", "tenure", paste0("year_", years[-1]))

demean <- function(v, grp) { v - ave(v, grp, FUN = mean) }

y_dm <- demean(df[["ln_wage"]], id)
X_dm <- as.matrix(as.data.frame(lapply(df[x_cols], function(v) demean(v, id))))

# Fit model
fit <- lm.fit(X_dm, y_dm)
coefs <- fit$coefficients
residuals <- fit$residuals

# 4. Cluster-Robust Variance-Covariance (Clustered on idcode)
XtX_inv <- solve(crossprod(X_dm))
Xe <- X_dm * residuals
Xe_g <- rowsum(Xe, id)
meat <- crossprod(Xe_g)

G <- N_ind
K <- ncol(X_dm)
# Small sample degrees-of-freedom adjustment matching Stata xtreg, fe vce(cluster)
adj <- (G / (G - 1)) * ((N_obs - 1) / (N_obs - K))
V_cl <- XtX_inv %*% meat %*% XtX_inv * adj

# Extract metrics
b_union <- as.numeric(coefs["union"])
se_union <- as.numeric(sqrt(V_cl["union", "union"]))
t_union <- abs(b_union / se_union)
# Residual degrees of freedom for clustered SEs: G - 1
df_r <- G - 1
p_union <- 2 * (1 - pt(t_union, df = df_r))

cat(sprintf("  Model: Two-Way Fixed Effects (N=%d, Workers=%d)\n", N_obs, N_ind))
cat(sprintf("  Union Premium: %.4f (SE: %.4f, t: %.2f, p: %.4e)\n", b_union, se_union, t_union, p_union))

# 5. Export metrics to CSV
metrics_out <- "outputs/metrics/r_raw_metrics.csv"
metrics_data <- data.frame(
  metric_key = c("sample_size_total", "unique_individuals", "union_premium_coef", "union_premium_se", "union_premium_pvalue"),
  metric_value = c(N_obs, N_ind, b_union, se_union, p_union),
  type = c("int", "int", "float", "float", "float"),
  decimals = c(0, 0, 4, 4, 4),
  unit = c("raw", "raw", "raw", "raw", "raw"),
  source = c("02_estimations.R:L35", "02_estimations.R:L36", "02_estimations.R:L60", "02_estimations.R:L61", "02_estimations.R:L65"),
  stringsAsFactors = FALSE
)

write.csv(metrics_data, metrics_out, row.names = FALSE)
cat(sprintf("  [OK] Exported 5 headline metrics -> %s\n", metrics_out))
cat("[STEP 2 DONE] R estimations complete.\n")
