* 01_clean_merge.do — Data Cleaning & Variable Construction
* NOTE: Never overwrite files inside data/raw/. Save cleaned files to data/processed/.

display as text "[STEP 1] Loading and cleaning raw datasets..."
capture webuse nlswork, clear
if _rc != 0 {
    display as text "Offline mode: loading cached panel_clean.dta..."
    use "data/processed/panel_clean.dta", clear
}
else {
    save "data/processed/panel_clean.dta", replace
}
