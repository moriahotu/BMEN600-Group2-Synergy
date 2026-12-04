"""
Step 14: Validation figure, drawn only from the files written by step 8.

Figure 8
  A. Agreement between the two reviewers (Cohen's kappa, Yes versus not Yes)
  B. Sensitivity and positive predictive value of each identification method
     for any mechanical complication, both groups weighted to 2020 to 2025 sizes

Usage:
  python code/14_validation_figures.py            (real results in results/validation)
  python code/14_validation_figures.py --test     (simulated test files; output marked SIMULATED)
"""

import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from config import ROOT, FIGURES, FIGDATA

TEST = "--test" in sys.argv
SRC = ROOT / ("quality_assurance/validation_code_test_SIMULATED" if TEST else "results/validation")
INK, MUTED, GRID = "#4A3B45", "#8A7682", "#F4DCE6"
SENS, PPV = "#8E6BBF", "#D45C87"
plt.rcParams.update({"font.family": "Inter", "font.size": 9, "text.color": INK, "axes.labelcolor": INK,
                     "axes.edgecolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
                     "axes.spines.top": False, "axes.spines.right": False, "pdf.fonttype": 42})
NAMES = {"CODE": "Patient-problem codes", "REASON": "Written reason", "COMBINED": "Codes + written reason",
         "REASON_EXPANDED": "Wider reason search*", "EXTENDED": "Extra text labels*",
         "DEVCODE": "Device-problem codes*", "ANYTEXT": "Keyword anywhere*"}
LAB = {"MECHANICAL": "Any mechanical", "BIOLOGICAL": "Any biological", "RUPTURE": "Rupture",
       "DEFLATION": "Deflation", "CAPSULAR_CONTRACTURE": "Capsular contracture"}


def ci(s):
    lo, hi = str(s).split(" (")[0].split(" to ")
    return float(lo), float(hi)


ag = pd.read_csv(SRC / "interrater_agreement.csv")
pf = pd.read_csv(SRC / "classification_performance.csv")
fig, (a, b) = plt.subplots(1, 2, figsize=(8.2, 4.0), gridspec_kw={"wspace": 1.05, "width_ratios": [0.8, 1.2]})

k = ag[ag["Group"].str.startswith("Whole") & ag["Label"].isin(LAB)].set_index("Label").loc[list(LAB)]
pairs = [("Reviewer 1 and reviewer 2", k, SENS, "o")]
extra = SRC / "interrater_agreement_with_adjudicator.csv"
if extra.exists():
    ex = pd.read_csv(extra)
    ex = ex[ex["Group"].str.startswith("Whole") & ex["Label"].isin(LAB)]
    pairs += [("Reviewer 1 and adjudicator", ex[ex["Pair"] == "Asma vs Moriah"].set_index("Label").loc[list(LAB)], PPV, "s"),
              ("Reviewer 2 and adjudicator", ex[ex["Pair"] == "Nazanin vs Moriah"].set_index("Label").loc[list(LAB)], INK, "D")]
y = np.arange(len(LAB))
offs = np.linspace(-0.22, 0.22, len(pairs)) if len(pairs) > 1 else [0]
for (name, d, colour, mk), off in zip(pairs, offs):
    v = d["Kappa (Yes vs not Yes)"]
    lo = (v - d["Kappa binary 95% CI low"]).clip(lower=0)
    hi = (d["Kappa binary 95% CI high"].clip(upper=1) - v).clip(lower=0)
    a.errorbar(v, y + off, xerr=[lo, hi], fmt=mk, color=colour, ms=4, elinewidth=0.9, capsize=1.5, label=name)
a.set_yticks(y, [LAB[l] for l in LAB]); a.invert_yaxis(); a.set_xlim(0, 1.06)
a.set_xlabel("Cohen's kappa, Yes versus not Yes (95% CI)"); a.set_title("A. Reviewer agreement", loc="left")
a.grid(axis="x", color=GRID, lw=0.6); a.set_axisbelow(True)
if len(pairs) > 1:
    a.legend(frameon=False, loc="lower left", bbox_to_anchor=(0, 1.08), ncol=1, fontsize=8)
k = pd.concat([d.reset_index().assign(Pair=name) for name, d, _, _ in pairs])

p = pf[(pf["Label"] == "MECHANICAL") & pf["Implant group"].str.startswith("Both")
       & (pf["Unclear handling"] == "Unclear excluded")].set_index("Method")
order = [m for m in NAMES if m in p.index]
y = np.arange(len(order))
for off, col, colour, lab in ((-0.17, "Sensitivity", SENS, "Sensitivity"), (0.17, "PPV", PPV, "Positive predictive value")):
    for yi, m in zip(y, order):
        v = p.loc[m, col]
        if pd.isna(v):
            b.text(2, yi + off, "not defined (no report labelled mechanical)", va="center", fontsize=7, color=MUTED)
            continue
        lo, hi = ci(p.loc[m, f"{col} 95% CI"]) if p.loc[m, f"{col} 95% CI"] != "n/a" else (v, v)
        b.errorbar(v, yi + off, xerr=[[v - lo], [hi - v]], fmt="o", color=colour, ms=4.5, elinewidth=0.9,
                   capsize=1.5)
b.set_yticks(y, [NAMES[m] for m in order]); b.invert_yaxis(); b.set_xlim(-3, 104); b.set_xticks([0, 20, 40, 60, 80, 100])
b.set_xlabel("Percent (95% bootstrap CI)"); b.set_title("B. Finding any mechanical complication", loc="left")
b.grid(axis="x", color=GRID, lw=0.6); b.set_axisbelow(True)
from matplotlib.lines import Line2D
b.legend([Line2D([], [], marker="o", ls="", color=SENS), Line2D([], [], marker="o", ls="", color=PPV)],
         ["Sensitivity", "Positive predictive value"], frameon=False, loc="lower left", bbox_to_anchor=(0, 1.08), ncol=2)
if TEST:
    fig.text(0.5, 0.5, "SIMULATED LABELS", fontsize=30, color="#E8C3D3", ha="center", va="center", rotation=20)

name = "Figure8_validation" + ("_SIMULATED_TEST" if TEST else "")
out = (ROOT / "quality_assurance" / "validation_code_test_SIMULATED") if TEST else FIGURES
for ext, kw in (("png", {"dpi": 300}), ("pdf", {})):
    fig.savefig(out / f"{name}.{ext}", bbox_inches="tight", facecolor="white", **kw)
pd.concat([k.assign(Panel="A"), p.loc[order].reset_index().assign(Panel="B")]).to_csv(
    (out if TEST else FIGDATA) / f"{name}_data.csv", index=False)
print("Saved", name)
