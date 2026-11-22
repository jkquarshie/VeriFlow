* 02_estimations.do — Empirical Estimations & Ground-Truth Metric Export
* Every statistic cited in draft_report.md must be posted to m_handle below.

display as text "[STEP 2] Running estimations and exporting ground-truth metrics..."

use "data/processed/panel_clean.dta", clear

* Set panel structure
xtset idcode year

* Run fixed-effects wage regression with clustered standard errors
xtreg ln_wage union age tenure i.year, fe vce(cluster idcode)

* Extract headline metrics
local n_obs = e(N)
local n_ind = e(N_g)
local b_union = _b[union]
local se_union = _se[union]
local t_union = abs(`b_union' / `se_union')
if !missing(e(df_r)) {
    local p_union = 2 * ttail(e(df_r), `t_union')
}
else {
    local p_union = 2 * (1 - normal(`t_union'))
}

* Export metrics to stata_raw_metrics.csv via m_handle
post m_handle ("sample_size_total")    (`n_obs')    ("int")   (0) ("raw") ("02_estimations.do:L17")
post m_handle ("unique_individuals")   (`n_ind')    ("int")   (0) ("raw") ("02_estimations.do:L18")
post m_handle ("union_premium_coef")   (`b_union')  ("float") (4) ("raw") ("02_estimations.do:L19")
post m_handle ("union_premium_se")     (`se_union') ("float") (4) ("raw") ("02_estimations.do:L20")
post m_handle ("union_premium_pvalue") (`p_union')  ("float") (4) ("raw") ("02_estimations.do:L21")

display as result "[STEP 2 DONE] 5 headline metrics posted successfully."
