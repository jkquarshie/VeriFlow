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
quietly xtreg ln_wage union age tenure i.year, fe vce(cluster idcode)

* ----------------------------------------------------------------
* 3. Coefficient plot — manual twoway scatter with error bars
* ----------------------------------------------------------------
preserve
    clear
    set obs 3
    gen str20 varname  = ""
    gen double coef    = .
    gen double ci_lo   = .
    gen double ci_hi   = .
    gen int    ypos    = _n

    quietly replace varname = "Union"  in 1
    quietly replace coef    = _b[union] in 1
    quietly replace ci_lo   = _b[union] - 1.96 * _se[union] in 1
    quietly replace ci_hi   = _b[union] + 1.96 * _se[union] in 1

    quietly replace varname = "Age"    in 2
    quietly replace coef    = _b[age]   in 2
    quietly replace ci_lo   = _b[age] - 1.96 * _se[age] in 2
    quietly replace ci_hi   = _b[age] + 1.96 * _se[age] in 2

    quietly replace varname = "Tenure" in 3
    quietly replace coef    = _b[tenure] in 3
    quietly replace ci_lo   = _b[tenure] - 1.96 * _se[tenure] in 3
    quietly replace ci_hi   = _b[tenure] + 1.96 * _se[tenure] in 3

    twoway ///
        (rcap ci_lo ci_hi ypos, horizontal lcolor(navy) lwidth(medthick)) ///
        (scatter ypos coef, msymbol(D) mcolor(navy) msize(medium)) ///
        , ///
        xline(0, lcolor(gs8) lpattern(dash)) ///
        bgcolor(white) ///
        plotregion(fcolor(white) lcolor(none)) ///
        graphregion(fcolor(white) lcolor(none)) ///
        ylabel(1 "Union Coverage" 2 "Age" 3 "Job Tenure", angle(0) labsize(medsmall) nogrid) ///
        ytitle("") ///
        xtitle("Point Estimate (95% CI)", size(medsmall)) ///
        title("Two-Way Fixed Effects: Key Predictors of Real Wage", size(medlarge) margin(b=3)) ///
        note("Robust standard errors clustered at individual worker level. Year FEs suppressed.", size(vsmall)) ///
        legend(off)

    graph export "outputs/figures/stata_coef_plot.png", replace width(1200)
    display as text "  [OK] stata_coef_plot.png exported."
restore

* ----------------------------------------------------------------
* 4. Wage distribution histogram by union status
* ----------------------------------------------------------------
use "data/processed/panel_clean.dta", clear

twoway ///
    (histogram ln_wage if union == 0, ///
        fcolor(navy%40) lcolor(navy%70) lwidth(vthin) ///
        fraction start(-1) width(0.1)) ///
    (histogram ln_wage if union == 1, ///
        fcolor(maroon%40) lcolor(maroon%70) lwidth(vthin) ///
        fraction start(-1) width(0.1)) ///
    , ///
    bgcolor(white) ///
    plotregion(fcolor(white) lcolor(none)) ///
    graphregion(fcolor(white) lcolor(none)) ///
    xtitle("Log Hourly Wage (ln_wage)", size(medsmall)) ///
    ytitle("Density", size(medsmall)) ///
    title("Wage Distribution by Union Membership Status", size(medlarge) margin(b=3)) ///
    legend(order(1 "Non-Union Workers" 2 "Union Covered Workers") ///
           position(1) ring(0) cols(1) ///
           region(lcolor(none)) size(medsmall))

graph export "outputs/figures/stata_wage_distribution.png", replace width(1200)
display as text "  [OK] stata_wage_distribution.png exported."

* ----------------------------------------------------------------
* 5. Done
* ----------------------------------------------------------------
display as text "[STEP 3] Figures generated successfully."
