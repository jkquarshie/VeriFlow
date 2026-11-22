* 03_figures.do — Figure Generation (Optional Step)
* Called by `make figures`, NOT by 00_master.do.
* Requires: data/processed/panel_clean.dta (produced by 01_clean_merge.do)
* Outputs:  outputs/figures/stata_coef_plot.png
*            outputs/figures/stata_wage_distribution.png

display as text "[STEP 3] Generating figures..."

* ----------------------------------------------------------------
* 0. Setup — ensure output directory exists
* ----------------------------------------------------------------
capture mkdir "outputs/figures"

* ----------------------------------------------------------------
* 1. Load clean panel data
* ----------------------------------------------------------------
use "data/processed/panel_clean.dta", clear

* ----------------------------------------------------------------
* 2. Re-run union wage regression to get estimates in memory
* ----------------------------------------------------------------
xtset idcode year
xtreg ln_wage union age tenure i.year, fe vce(cluster idcode)

* ----------------------------------------------------------------
* 3. Coefficient plot — prefer coefplot, fall back to manual twoway
* ----------------------------------------------------------------

* Attempt 1: coefplot (SSC package)
capture {
    * This block fails silently if coefplot is not installed
    which coefplot
    coefplot, ///
        keep(union age tenure) ///
        xline(0, lcolor(gs8) lpattern(dash)) ///
        msymbol(D) mcolor(navy) msize(medium) ///
        ciopts(lcolor(navy) lwidth(medthick)) ///
        scheme(s1mono) ///
        bgcolor(white) ///
        plotregion(fcolor(white) lcolor(none)) ///
        graphregion(fcolor(white) lcolor(none)) ///
        xtitle("Coefficient estimate (95% CI)", size(medsmall)) ///
        ytitle("") ///
        title("Union Wage Premium: FE Regression Coefficients", ///
              size(medlarge) margin(b=3)) ///
        note("Clustered SE by individual. Year FEs included but suppressed.", ///
             size(vsmall)) ///
        grid(none)
    local coefplot_ok = 1
}

* Attempt 2: manual twoway scatter fallback if coefplot not available
if _rc != 0 | "`coefplot_ok'" == "" {
    display as text "  [INFO] coefplot not found — using manual twoway fallback."

    * Extract coefficients and CIs for key regressors
    local vars "union age tenure"
    local n_vars : word count `vars'

    * Store results in a temp dataset
    preserve
        clear
        local nrow = `n_vars'
        set obs `nrow'
        gen str20 varname  = ""
        gen double coef    = .
        gen double ci_lo   = .
        gen double ci_hi   = .
        gen int    ypos    = .

        local i = 1
        foreach v of local vars {
            quietly replace varname = "`v'"          in `i'
            quietly replace coef    = _b[`v']        in `i'
            quietly replace ci_lo   = _b[`v'] - 1.96 * _se[`v'] in `i'
            quietly replace ci_hi   = _b[`v'] + 1.96 * _se[`v'] in `i'
            quietly replace ypos    = `i'            in `i'
            local ++i
        }

        label define ylbl 1 "union" 2 "age" 3 "tenure", replace
        label values ypos ylbl

        twoway ///
            (rcap ci_lo ci_hi ypos, horizontal lcolor(navy) lwidth(medthick)) ///
            (scatter ypos coef, msymbol(D) mcolor(navy) msize(medium)) ///
            , ///
            xline(0, lcolor(gs8) lpattern(dash)) ///
            bgcolor(white) ///
            plotregion(fcolor(white) lcolor(none)) ///
            graphregion(fcolor(white) lcolor(none)) ///
            ylabel(1 "union" 2 "age" 3 "tenure", angle(0) labsize(medsmall)) ///
            ytitle("") ///
            xtitle("Coefficient estimate (95% CI)", size(medsmall)) ///
            title("Union Wage Premium: FE Regression Coefficients", ///
                  size(medlarge) margin(b=3)) ///
            note("Clustered SE by individual. Year FEs included but suppressed.", ///
                 size(vsmall)) ///
            legend(off) ///
            grid(none)
    restore
}

graph export "outputs/figures/stata_coef_plot.png", replace width(1200)
display as text "  [OK] stata_coef_plot.png exported."

* ----------------------------------------------------------------
* 4. Wage distribution histogram by union status
* ----------------------------------------------------------------

* Reload data (may have been modified by preserve/restore block)
use "data/processed/panel_clean.dta", clear

twoway ///
    (histogram ln_wage if union == 0, ///
        fcolor(navy%40) lcolor(navy%60) lwidth(vthin) ///
        frequency start(-1) width(0.1)) ///
    (histogram ln_wage if union == 1, ///
        fcolor(maroon%40) lcolor(maroon%60) lwidth(vthin) ///
        frequency start(-1) width(0.1)) ///
    , ///
    bgcolor(white) ///
    plotregion(fcolor(white) lcolor(none)) ///
    graphregion(fcolor(white) lcolor(none)) ///
    xtitle("Log hourly wage (ln_wage)", size(medsmall)) ///
    ytitle("Frequency", size(medsmall)) ///
    title("Log Wage Distribution by Union Status", ///
          size(medlarge) margin(b=3)) ///
    legend(order(1 "Non-union" 2 "Union") ///
           position(1) ring(0) cols(1) ///
           region(lcolor(none)) size(medsmall)) ///
    grid(none)

graph export "outputs/figures/stata_wage_distribution.png", replace width(1200)
display as text "  [OK] stata_wage_distribution.png exported."

* ----------------------------------------------------------------
* 5. Done
* ----------------------------------------------------------------
display as text "[STEP 3] Figures generated successfully."
