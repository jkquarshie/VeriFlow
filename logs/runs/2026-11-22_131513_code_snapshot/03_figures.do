* 03_figures.do — Figure Generation (Publication Quality)
* Called by `make figures`, NOT by 00_master.do.
* Requires: data/processed/panel_clean.dta (produced by 01_clean_merge.do)
* Outputs:  outputs/figures/stata_coef_plot.png
*            outputs/figures/stata_wage_distribution.png

display as text "[STEP 3] Generating publication-grade figures..."

* ----------------------------------------------------------------
* 0. Scheme & Directory Setup
* ----------------------------------------------------------------
capture mkdir "outputs/figures"

* Set modern publication scheme if installed, falling back cleanly
capture set scheme cleanplots12
if _rc != 0 {
    capture set scheme cleanplots
    if _rc != 0 {
        capture set scheme s1mono
    }
}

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
* 3. Coefficient plot — horizontal points with 95% error bars & labels
* ----------------------------------------------------------------
preserve
    clear
    set obs 3
    gen str30 varname  = ""
    gen double coef    = .
    gen double ci_lo   = .
    gen double ci_hi   = .
    gen str16  label_str = ""
    gen int    ypos    = _n

    quietly replace varname = "Union Coverage" in 1
    quietly replace coef    = _b[union] in 1
    quietly replace ci_lo   = _b[union] - 1.96 * _se[union] in 1
    quietly replace ci_hi   = _b[union] + 1.96 * _se[union] in 1
    quietly replace label_str = string(coef, "%9.4f") in 1

    quietly replace varname = "Age" in 2
    quietly replace coef    = _b[age] in 2
    quietly replace ci_lo   = _b[age] - 1.96 * _se[age] in 2
    quietly replace ci_hi   = _b[age] + 1.96 * _se[age] in 2
    quietly replace label_str = string(coef, "%9.4f") in 2

    quietly replace varname = "Job Tenure" in 3
    quietly replace coef    = _b[tenure] in 3
    quietly replace ci_lo   = _b[tenure] - 1.96 * _se[tenure] in 3
    quietly replace ci_hi   = _b[tenure] + 1.96 * _se[tenure] in 3
    quietly replace label_str = string(coef, "%9.4f") in 3

    twoway ///
        (rcap ci_lo ci_hi ypos, horizontal lcolor("30 64 120") lwidth(medthick)) ///
        (scatter ypos coef, msymbol(circle) mcolor("30 64 120") msize(medium) ///
            mlabel(label_str) mlabposition(12) mlabgap(2) mlabsize(vsmall) mlabcolor("30 64 120")) ///
        , ///
        xline(0, lcolor(gs10) lpattern(dash) lwidth(thin)) ///
        bgcolor(white) ///
        plotregion(fcolor(white) lcolor(none) margin(medium)) ///
        graphregion(fcolor(white) lcolor(none) margin(medium)) ///
        ylabel(1 "Union Coverage" 2 "Age" 3 "Job Tenure", angle(0) labsize(medsmall) nogrid) ///
        ytitle("") ///
        xtitle("Point Estimate (95% Clustered CI)", size(medsmall) margin(t=2)) ///
        title("Two-Way Fixed Effects: Key Predictors of Real Hourly Wage", size(medium) margin(b=2) span) ///
        subtitle("Dependent variable: ln_wage | Individual & Year Fixed Effects", size(vsmall) margin(b=3) span) ///
        note("Note: Robust standard errors clustered at worker level (idcode). Baseline N=19,010 across 4,134 workers.", size(tiny)) ///
        legend(off)

    graph export "outputs/figures/stata_coef_plot.png", replace width(2000)
    graph export "outputs/figures/stata_coef_plot.svg", replace
    display as text "  [OK] stata_coef_plot.png & .svg exported (2000px)."
restore

* ----------------------------------------------------------------
* 4. Wage distribution with smooth kernel densities
* ----------------------------------------------------------------
use "data/processed/panel_clean.dta", clear

twoway ///
    (histogram ln_wage if union == 0, ///
        fcolor("30 64 120%25") lcolor("30 64 120%50") lwidth(vthin) ///
        fraction start(-1) width(0.12)) ///
    (histogram ln_wage if union == 1, ///
        fcolor("180 40 40%25") lcolor("180 40 40%50") lwidth(vthin) ///
        fraction start(-1) width(0.12)) ///
    (kdensity ln_wage if union == 0, ///
        lcolor("30 64 120") lwidth(medthick)) ///
    (kdensity ln_wage if union == 1, ///
        lcolor("180 40 40") lwidth(medthick)) ///
    , ///
    bgcolor(white) ///
    plotregion(fcolor(white) lcolor(none) margin(medium)) ///
    graphregion(fcolor(white) lcolor(none) margin(medium)) ///
    xtitle("Log Hourly Wage (ln_wage)", size(medsmall) margin(t=2)) ///
    ytitle("Density / Fraction", size(medsmall) margin(r=2)) ///
    title("Wage Distribution by Union Membership Status", size(medium) margin(b=2) span) ///
    subtitle("National Longitudinal Survey of Young Women (NLSW)", size(vsmall) margin(b=3) span) ///
    legend(order(3 "Non-Union Density" 4 "Union Density" 1 "Non-Union Hist" 2 "Union Hist") ///
           position(11) ring(0) cols(2) ///
           region(lcolor(none) fcolor(white%80)) size(vsmall)) ///
    note("Note: Distribution reveals rightward shift and wage compression for union-covered workers.", size(tiny))

graph export "outputs/figures/stata_wage_distribution.png", replace width(2000)
display as text "  [OK] stata_wage_distribution.png exported (2000px)."

* ----------------------------------------------------------------
* 5. Done
* ----------------------------------------------------------------
display as text "[STEP 3] Figures generated successfully."
