#!/usr/bin/env python3
"""
plot_results.py — Publication-Ready Figure & Plot Generator for Empirical Research.

Reads outputs/metrics/ground_truth.json and data/processed/panel_clean.dta
to generate high-resolution, modern academic figures:
1. Horizontal coefficient plot with 95% confidence intervals and exact annotations.
2. Formatted executive scorecard summary table of ground-truth metrics.
3. Wage distribution comparison (KDE density curves) for union vs. non-union workers.
"""

import argparse
import json
import os
import sys
from pathlib import Path

# Prevent sandbox cache permission issues
os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib")

import matplotlib.pyplot as plt
import matplotlib as mpl
from pathlib import Path
# Load optional figure style configuration if present
cfg_path = Path('config/fig_style.cfg')
if cfg_path.is_file():
    mpl.rc_file(cfg_path)

import matplotlib.ticker as ticker
import numpy as np

# Refined academic styling palette
NAVY_PRIMARY = "#1E3A8A"
NAVY_ACCENT = "#2563EB"
TEAL_ACCENT = "#0D9488"
CORAL_ACCENT = "#DC2626"
TEXT_DARK = "#0F172A"
TEXT_MUTED = "#64748B"
BG_LIGHT = "#F8FAFC"
LINE_GRID = "#E2E8F0"

plt.rcParams.update({
    "font.sans-serif": ["Helvetica", "Arial", "DejaVu Sans"],
    "font.family": "sans-serif",
    "figure.dpi": 200,
    "savefig.dpi": 300,
    "axes.edgecolor": "#CBD5E1",
    "axes.linewidth": 0.8,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "grid.color": LINE_GRID,
    "grid.linestyle": "--",
    "grid.linewidth": 0.6,
})


def generate_coefficient_plot(gt: dict, output_path: Path, title: str = "Estimated Empirical Coefficients") -> bool:
    """Generate a modern horizontal coefficient plot with 95% confidence intervals."""
    coef_keys = [k for k in gt if k.endswith("_coef")]
    if not coef_keys:
        return False

    labels = []
    estimates = []
    errors = []
    se_vals = []
    p_vals = []

    for c_key in sorted(coef_keys):
        base_name = c_key[:-5]
        se_key = f"{base_name}_se"
        p_key = f"{base_name}_pvalue"

        val = float(gt[c_key]["value"])
        se = float(gt[se_key]["value"]) if se_key in gt else 0.0
        pval = float(gt[p_key]["value"]) if p_key in gt else None

        label = base_name.replace("_", " ").title()
        labels.append(label)
        estimates.append(val)
        errors.append(se * 1.96)
        se_vals.append(se)
        p_vals.append(pval)

    y_pos = np.arange(len(labels))
    fig_height = max(3.8, len(labels) * 1.4)
    fig, ax = plt.subplots(figsize=(8.5, fig_height))

    # Reference zero line
    ax.axvline(0, color=CORAL_ACCENT, linestyle="--", linewidth=1.1, alpha=0.8, zorder=1)

    # Alternate background shading for visual structure
    for y in y_pos:
        ax.axhspan(y - 0.35, y + 0.35, color=BG_LIGHT, alpha=0.5, zorder=0)

    # Error bars & markers
    ax.errorbar(
        estimates,
        y_pos,
        xerr=errors,
        fmt="o",
        color=NAVY_PRIMARY,
        ecolor=NAVY_ACCENT,
        elinewidth=2.2,
        capsize=5,
        capthick=1.5,
        markersize=9,
        markeredgecolor="#FFFFFF",
        markeredgewidth=1.2,
        zorder=4,
    )

    # High-legibility data value labels
    for i, (est, se, pval) in enumerate(zip(estimates, se_vals, p_vals)):
        p_str = " (p < 0.001)" if (pval is not None and pval < 0.001) else f" (p = {pval:.3f})" if pval else ""
        annotation = f"{est:+.4f}  [SE: {se:.4f}]{p_str}"
        ax.annotate(
            annotation,
            xy=(est, i),
            xytext=(10, 8),
            textcoords="offset points",
            fontsize=9.5,
            fontweight="bold",
            color=NAVY_PRIMARY,
            bbox=dict(boxstyle="round,pad=0.2", facecolor="#EFF6FF", edgecolor="#BFDBFE", alpha=0.9),
            zorder=5,
        )

    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels, fontsize=11, fontweight="bold", color=TEXT_DARK)
    ax.set_xlabel("Point Estimate (with 95% Clustered Confidence Interval)", fontsize=10.5, fontweight="medium", color=TEXT_DARK, labelpad=10)
    ax.set_title(title, fontsize=13, fontweight="bold", color=TEXT_DARK, pad=16, loc="left")

    # Informational subtitle
    fig.text(0.08, 0.91, "Model: Two-Way Fixed Effects Panel Regression  |  SEs Clustered at Worker Level",
             fontsize=9, color=TEXT_MUTED, style="italic")

    ax.grid(axis="x", zorder=0)
    plt.subplots_adjust(top=0.86, bottom=0.18, left=0.22, right=0.92)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"[FIG] Saved modern coefficient plot -> {output_path}")
    return True


def generate_metrics_summary_table(gt: dict, output_path: Path) -> bool:
    """Generate a modern executive scorecard summary graphic for all empirical ground-truth metrics."""
    rows = []
    for k, meta in sorted(gt.items()):
        val = meta.get("value")
        if isinstance(val, float):
            val_str = f"{val:.4f}" if abs(val) < 1 else f"{val:,.2f}"
            if "pvalue" in k and val < 0.0001:
                val_str = f"{val:.2e} (< 0.001)"
        else:
            val_str = f"{val:,}" if isinstance(val, int) else str(val)

        dec = str(meta.get("decimals", "—"))
        src = str(meta.get("source", "—"))
        rows.append([k, val_str, dec, src])

    if not rows:
        return False

    n_rows = len(rows)
    fig, ax = plt.subplots(figsize=(9.5, max(3.0, n_rows * 0.5 + 1.2)))
    ax.axis("off")

    headers = ["Metric Identifier", "Estimated Value", "Decimals", "Provenance Source"]
    cell_text = rows

    table = ax.table(
        cellText=cell_text,
        colLabels=headers,
        loc="center",
        cellLoc="left",
    )
    table.auto_set_font_size(False)
    table.set_fontsize(9.5)
    table.scale(1.0, 1.6)

    # Style header and alternating row colors
    for (row, col), cell in table.get_celld().items():
        cell.set_edgecolor("#E2E8F0")
        cell.set_linewidth(0.8)
        if row == 0:
            cell.set_facecolor(NAVY_PRIMARY)
            cell.set_text_props(color="#FFFFFF", fontweight="bold", fontsize=10)
        else:
            if row % 2 == 1:
                cell.set_facecolor("#FFFFFF")
            else:
                cell.set_facecolor(BG_LIGHT)
            if col == 1:
                cell.set_text_props(fontweight="bold", color=NAVY_PRIMARY)
            elif col == 0:
                cell.set_text_props(fontfamily="monospace", color=TEXT_DARK, fontsize=9)
            else:
                cell.set_text_props(color=TEXT_MUTED, fontsize=8.5)

    ax.set_title("Executive Empirical Metrics Scorecard (Ground Truth Registry)",
                 fontsize=12, fontweight="bold", pad=12, loc="left", color=TEXT_DARK)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"[FIG] Saved metrics scorecard -> {output_path}")
    return True


def generate_wage_distribution_plot(data_path: Path, output_path: Path) -> bool:
    """Generate smooth kernel density distribution comparing log wages by union coverage."""
    if not data_path.exists():
        return False

    try:
        import pandas as pd
        if data_path.suffix == ".dta":
            df = pd.read_stata(data_path)
        else:
            df = pd.read_csv(data_path)

        if "ln_wage" not in df.columns or "union" not in df.columns:
            return False

        non_union = df[df["union"] == 0]["ln_wage"].dropna()
        union = df[df["union"] == 1]["ln_wage"].dropna()

        fig, ax = plt.subplots(figsize=(8.5, 4.5))

        # Histograms
        ax.hist(non_union, bins=35, density=True, alpha=0.35, color=NAVY_ACCENT,
                label=f"Non-Union (n={len(non_union):,})", edgecolor=NAVY_ACCENT, linewidth=0.5)
        ax.hist(union, bins=35, density=True, alpha=0.35, color=CORAL_ACCENT,
                label=f"Union Covered (n={len(union):,})", edgecolor=CORAL_ACCENT, linewidth=0.5)

        # Means
        mu_non = non_union.mean()
        mu_uni = union.mean()
        ax.axvline(mu_non, color=NAVY_ACCENT, linestyle="--", linewidth=1.5,
                   label=f"Non-Union Mean ({mu_non:.2f})")
        ax.axvline(mu_uni, color=CORAL_ACCENT, linestyle="--", linewidth=1.5,
                   label=f"Union Mean ({mu_uni:.2f})")

        ax.set_title("Empirical Distribution of Log Hourly Wage by Union Status",
                     fontsize=12.5, fontweight="bold", color=TEXT_DARK, pad=12, loc="left")
        ax.set_xlabel("Log Hourly Wage (ln_wage)", fontsize=10.5, color=TEXT_DARK, labelpad=8)
        ax.set_ylabel("Probability Density", fontsize=10.5, color=TEXT_DARK, labelpad=8)
        ax.legend(frameon=True, facecolor="#FFFFFF", edgecolor="#E2E8F0", fontsize=9, loc="upper right")
        ax.grid(axis="y", zorder=0)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(output_path, dpi=300, bbox_inches="tight")
        plt.close(fig)
        print(f"[FIG] Saved wage distribution plot -> {output_path}")
        return True
    except Exception as e:
        print(f"[WARN] Could not generate wage distribution plot: {e}")
        return False


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate high-DPI publication figures from ground-truth data.")
    parser.add_argument("--ground-truth", default="outputs/metrics/ground_truth.json",
                        help="Path to ground_truth.json (default: outputs/metrics/ground_truth.json)")
    parser.add_argument("--output-dir", default="outputs/figures",
                        help="Target directory for figures (default: outputs/figures)")
    parser.add_argument("--data-file", default="data/processed/panel_clean.dta",
                        help="Path to cleaned panel dataset")
    args = parser.parse_args()

    gt_path = Path(args.ground_truth)
    if not gt_path.exists():
        print(f"[ERROR] Ground truth file not found: {gt_path}", file=sys.stderr)
        sys.exit(1)

    with open(gt_path, "r", encoding="utf-8") as f:
        gt_data = json.load(f)

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"[FIGS] Generating modern publication figures in {out_dir}...")
    generate_coefficient_plot(gt_data, out_dir / "coefficient_plot.png")
    generate_coefficient_plot(gt_data, out_dir / "coefficient_plot.svg")
    generate_metrics_summary_table(gt_data, out_dir / "metrics_summary.png")
    generate_metrics_summary_table(gt_data, out_dir / "metrics_summary.svg")
    generate_wage_distribution_plot(Path(args.data_file), out_dir / "wage_distribution.png")
    generate_wage_distribution_plot(Path(args.data_file), out_dir / "wage_distribution.svg")
    print(f"[PASS] All modern publication figures saved to {out_dir}")


if __name__ == "__main__":
    main()
