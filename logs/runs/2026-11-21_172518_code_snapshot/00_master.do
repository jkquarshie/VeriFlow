* 00_master.do — Master Stata Batch Execution Script
clear all
set more off
capture log close

* Initialize structured metric export file for bridge_stata.py -> ground_truth.json
cap postclose m_handle
postfile m_handle str64 metric_key double value str12 type int decimals str12 unit str64 source ///
    using "outputs/metrics/stata_raw_metrics.dta", replace

* Run modular pipeline steps
do "src/stata/01_clean_merge.do"
do "src/stata/02_estimations.do"

* Close metric export stream cleanly and export delimited CSV for Python bridge
postclose m_handle
use "outputs/metrics/stata_raw_metrics.dta", clear
export delimited using "outputs/metrics/stata_raw_metrics.csv", replace
display as result "[DONE] Master do-file completed successfully."
