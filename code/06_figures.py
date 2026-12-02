"""
Step 6: Publication figures.

Every figure is drawn only from the tables written by steps 4 and 5, so the
plotted values are the reported values. Each figure is saved as PNG (600 dpi),
PDF and SVG, and the exact numbers behind it are saved in figures/figure_data/.

Colours follow the study's pink palette: silicone = lavender (#8E6BBF) and
saline = rose (#D45C87), with dark plum (#4A3B45) for text and outlines and
Inter as the only font. The two group colours differ in lightness as well as
hue, and groups are also labelled directly, so colour is never the only cue.
"""

import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import FancyBboxPatch

from config import TABLES, FIGURES, FIGDATA, QA, YEARS, PROCESSED

COL = {"Silicone": "#8E6BBF", "Saline": "#D45C87"}
INK, MUTED, GRID = "#4A3B45", "#8A7682", "#F4DCE6"
SOFT = {"Silicone": "#EFE7F8", "Saline": "#FBE3EC"}
plt.rcParams.update({
    "font.family": "Inter", "font.size": 9, "axes.titlesize": 10, "axes.labelsize": 9,
    "xtick.labelsize": 8.5, "ytick.labelsize": 8.5, "legend.fontsize": 8.5,
    "text.color": INK, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED,
    "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": 0.8,
    "svg.fonttype": "none", "pdf.fonttype": 42, "figure.dpi": 100,
})
GROUPS = ["Silicone", "Saline"]
manifest = {}


def save(fig, name, data, title):
    for ext, kw in [("png", {"dpi": 600}), ("pdf", {}), ("svg", {})]:
        fig.savefig(FIGURES / f"{name}.{ext}", bbox_inches="tight", facecolor="white", **kw)
    prev = FIGURES / "docx_preview"
    prev.mkdir(exist_ok=True)
    fig.savefig(prev / f"{name}.png", dpi=200, bbox_inches="tight", facecolor="white")
    from PIL import Image
    w, h = Image.open(prev / f"{name}.png").size
    (prev / f"{name}.json").write_text(json.dumps({"w": w, "h": h}))
    data.to_csv(FIGDATA / f"{name}_data.csv", index=False)
    manifest[name] = {"title": title, "data": f"figures/figure_data/{name}_data.csv"}
    plt.close(fig)


def grid(ax, axis="x"):
    ax.grid(axis=axis, color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)


T = pd.read_pickle(PROCESSED / "tables.pkl")
cleaning = pd.read_csv(QA / "cleaning_log.csv")
cmp_ = pd.read_pickle(PROCESSED / "comparison_set.pkl")
N = cmp_["IMPLANT_TYPE"].value_counts()

# =====================================================================
# Figure 1: report selection flow
# =====================================================================
dev = pd.read_csv(PROCESSED / "analysis_dataset_2020-2025.csv", dtype=str, keep_default_na=False,
                  usecols=["MDR_REPORT_KEY", "IMPLANT_TYPE", "HAS_PROBLEM_CODE", "IN_COMPARISON"])
n_all = len(dev)
n_both = int(dev["IMPLANT_TYPE"].eq("Both").sum())
single = dev[dev["IMPLANT_TYPE"].isin(GROUPS)]
noprob = single[single["HAS_PROBLEM_CODE"].eq("0")]["IMPLANT_TYPE"].value_counts()
inc = dev[dev["IN_COMPARISON"].eq("1")]["IMPLANT_TYPE"].value_counts()
dev_rows = int(cleaning.loc[cleaning["check"].eq("Device rows with product code FTR or FWM"), "result"]
               .iloc[0].replace(",", ""))
flow = pd.DataFrame([
    {"Box": "Device records with product code FTR or FWM, received 2020 to 2025", "n": dev_rows},
    {"Box": "Unique reports (MDR report keys) linked to master records", "n": n_all},
    {"Box": "Excluded: report lists both FTR and FWM", "n": n_both},
    {"Box": "Excluded: no patient-problem code (silicone)", "n": int(noprob.get("Silicone", 0))},
    {"Box": "Excluded: no patient-problem code (saline)", "n": int(noprob.get("Saline", 0))},
    {"Box": "Silicone reports in comparison", "n": int(inc["Silicone"])},
    {"Box": "Saline reports in comparison", "n": int(inc["Saline"])},
])
assert flow.loc[1, "n"] - n_both - noprob.sum() == inc.sum()

fig, ax = plt.subplots(figsize=(7.2, 5.4))
ax.set_xlim(0, 100); ax.set_ylim(0, 108); ax.axis("off")


def box(x, y, w, h, text, edge=MUTED, fill="#FFF7FA", bold=False, fs=8.5):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2",
                                linewidth=0.9, edgecolor=edge, facecolor=fill))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=INK,
            fontweight="bold" if bold else "normal", wrap=True)


def arrow(x1, y1, x2, y2):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle="-|>", color=MUTED, lw=0.9, shrinkA=0, shrinkB=0))


box(14, 84, 52, 13, f"FDA MAUDE device records with product code\nFTR or FWM, received 2020 to 2025\n"
                    f"n = {dev_rows:,} device records")
box(14, 62, 52, 13, f"Unique reports (MDR report keys),\nall linked to a master record\nn = {n_all:,} reports")
box(68, 46, 31, 26, f"Excluded\n\nBoth FTR and FWM: {n_both}\nNo patient-problem code: {noprob.sum()}\n"
                    f"(silicone {noprob.get('Silicone', 0)}, saline {noprob.get('Saline', 0)})", fs=7.8)
box(14, 38, 52, 11, f"Reports in the two-group comparison\nn = {inc.sum():,}", bold=True)
box(2, 10, 40, 12, f"Silicone gel-filled (FTR only)\nn = {inc['Silicone']:,}", edge=COL["Silicone"], fill=SOFT["Silicone"])
box(48, 10, 40, 12, f"Saline-filled (FWM only)\nn = {inc['Saline']:,}", edge=COL["Saline"], fill=SOFT["Saline"])
arrow(40, 83.4, 40, 75.8)
arrow(40, 61.4, 40, 49.8)
arrow(40, 56, 67.4, 59)
arrow(30, 37.4, 22, 22.8)
arrow(50, 37.4, 68, 22.8)
ax.text(0, 107, "Selection of MAUDE breast implant reports, 2020 to 2025", fontsize=10,
        fontweight="bold", color=INK, va="top")
save(fig, "Figure1_report_selection_flow", flow, "Selection of MAUDE breast implant reports, 2020 to 2025")

# =====================================================================
# Figure 2: mechanical and biological shares by implant group
# =====================================================================
t2 = T["T2_primary_mechanical_biological"]
t2b = T["T2b_mutually_exclusive_categories"]
fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.3), gridspec_kw={"width_ratios": [1, 1.35], "wspace": 0.75})
ax = axes[0]
labels = ["Any mechanical\ncomplication", "Any biological\ncomplication"]
y = np.arange(len(labels))
h = 0.36
for i, g in enumerate(GROUPS):
    vals = t2[f"{g} %"].values
    lo = vals - t2[f"{g} 95% CI low"].values
    hi = t2[f"{g} 95% CI high"].values - vals
    yy = y + (i - 0.5) * h
    ax.barh(yy, vals, height=h * 0.92, color=COL[g], label=f"{g} (n = {N[g]:,})")
    ax.errorbar(vals, yy, xerr=[lo, hi], fmt="none", ecolor=INK, elinewidth=0.8, capsize=2)
    for v, yv in zip(vals, yy):
        ax.text(v + 1.5, yv, f"{v:.1f}%", va="center", fontsize=8, color=INK)
ax.set_yticks(y, labels); ax.invert_yaxis()
ax.set_xlim(0, 100); ax.set_xlabel("Reports in group (%)")
ax.set_title("A. Complication categories (not exclusive)", loc="left")
grid(ax)
ax = axes[1]
cats = list(t2b["Measure"])
short = ["Mechanical only", "Biological only", "Both mechanical\nand biological",
         "Neither (other\nreported problem)", "Not classifiable"]
y = np.arange(len(cats))
for i, g in enumerate(GROUPS):
    vals = t2b[f"{g} %"].values
    yy = y + (i - 0.5) * h
    ax.barh(yy, vals, height=h * 0.92, color=COL[g])
    for v, yv in zip(vals, yy):
        ax.text(v + 1.2, yv, f"{v:.1f}%", va="center", fontsize=7.5, color=INK)
ax.set_yticks(y, short); ax.invert_yaxis()
ax.set_xlim(0, 75); ax.set_xlabel("Reports in group (%)")
ax.set_title("B. Mutually exclusive categories", loc="left")
grid(ax)
fig.legend(*axes[0].get_legend_handles_labels(), loc="upper left", ncol=2, frameon=False,
           bbox_to_anchor=(0.0, 1.02))
fig.suptitle("Mechanical and biological complications in silicone and saline reports",
             x=0.0, ha="left", fontsize=10, fontweight="bold", y=1.09)
d2 = pd.concat([t2.assign(Panel="A"), t2b.assign(Panel="B")])[
    ["Panel", "Measure"] + [f"{g} {s}" for g in GROUPS for s in ["n", "N", "%", "95% CI low", "95% CI high"]]]
save(fig, "Figure2_mechanical_biological_by_group", d2,
     "Mechanical and biological complications in silicone and saline reports")

# =====================================================================
# Figure 3: annual reports and annual shares
# =====================================================================
t5 = T["T5_annual_by_group"]
fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.2), gridspec_kw={"wspace": 0.32, "width_ratios": [1, 0.9]})
ax = axes[0]
x = np.arange(len(YEARS))
w = 0.38
for i, g in enumerate(GROUPS):
    v = t5[t5["Group"] == g]["Reports"].values
    ax.bar(x + (i - 0.5) * w, v, width=w * 0.92, color=COL[g], label=g)
ax.set_xticks(x, YEARS)
ax.set_ylabel("Reports received (n)")
ax.set_ylim(0, 35000)
ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{int(v):,}"))
ax.set_title("A. Reports received per year", loc="left")
grid(ax, "y")
ax.legend(frameon=False, loc="upper left", ncol=2)
ax = axes[1]
for g in GROUPS:
    s = t5[t5["Group"] == g]
    for outcome, ls, mk in [("Mechanical", "-", "o"), ("Biological", "--", "s")]:
        ax.fill_between(x, s[f"{outcome} 95% CI low"], s[f"{outcome} 95% CI high"], color=COL[g], alpha=0.18, lw=0)
        ax.plot(x, s[f"{outcome} %"], ls=ls, marker=mk, ms=4, lw=1.6, color=COL[g])
        ax.text(x[-1] + 0.25, s[f"{outcome} %"].iloc[-1], f"{g},\n{outcome.lower()}", va="center",
                fontsize=7, color=INK, clip_on=False, linespacing=0.95)
ax.set_xticks(x, YEARS); ax.set_xlim(-0.3, len(YEARS) - 0.7)
ax.set_ylim(0, 100); ax.set_ylabel("Reports in group and year (%)")
ax.set_title("B. Share with each complication category", loc="left")
grid(ax, "y")
fig.suptitle("Annual reports and complication categories, 2020 to 2025",
             x=0.0, ha="left", fontsize=10, fontweight="bold", y=1.03)
d3 = t5[["Year", "Group", "Reports"] + [c for c in t5.columns if c.startswith(("Mechanical", "Biological"))]]
save(fig, "Figure3_annual_trends", d3, "Annual reports and complication categories, 2020 to 2025")

# =====================================================================
# Figure 4: detailed categories with differences
# =====================================================================
t3 = T["T3_detailed_categories"].copy()
order = ["Rupture", "Deflation", "Leak", "Capsular contracture", "Seroma, hematoma or granuloma",
         "Infection", "Pain", "Systemic symptoms", "Lymphoma or BIA-ALCL",
         "Failure of Implant code (unclassified)", "Deformity/Disfigurement code (unclassified)"]
t3 = t3.set_index("Measure").loc[order].reset_index()
fig, axes = plt.subplots(1, 2, figsize=(7.4, 4.2), sharey=True, gridspec_kw={"width_ratios": [1.15, 1], "wspace": 0.08})
y = np.arange(len(t3))
ax = axes[0]
for g, mk, ms, mfc in zip(GROUPS, ["o", "s"], [4.5, 7], [None, "none"]):
    ax.errorbar(t3[f"{g} %"], y, xerr=[t3[f"{g} %"] - t3[f"{g} 95% CI low"], t3[f"{g} 95% CI high"] - t3[f"{g} %"]],
                fmt=mk, ms=ms, color=COL[g], mfc=mfc if mfc else COL[g], mew=1.3, ecolor=COL[g],
                elinewidth=0.8, label=g, zorder=3 if g == "Silicone" else 4)
for yi, (a, b) in enumerate(zip(t3["Silicone %"], t3["Saline %"])):
    ax.plot([a, b], [yi, yi], color=GRID, lw=2, zorder=1)
ax.set_yticks(y, ["Rupture", "Deflation", "Leak", "Capsular contracture", "Seroma, hematoma\nor granuloma",
                  "Infection", "Pain", "Systemic symptoms", "Lymphoma or BIA-ALCL",
                  "Failure of Implant\n(code, unclassified)", "Deformity/Disfigurement\n(code, unclassified)"])
ax.invert_yaxis()
ax.axhline(2.5, color=MUTED, lw=0.5, ls=":"); ax.axhline(6.5, color=MUTED, lw=0.5, ls=":")
ax.axhline(8.5, color=MUTED, lw=0.5, ls=":")
ax.set_xlim(0, 60); ax.set_xlabel("Reports in group (%)")
ax.set_title("A. Share of reports", loc="left")
ax.legend(frameon=False, loc="center right", bbox_to_anchor=(1.0, 0.55))
grid(ax)
ax = axes[1]
d = t3["Difference (pp)"]
ax.errorbar(d, y, xerr=[d - t3["Difference 95% CI low"], t3["Difference 95% CI high"] - d], fmt="D", ms=4,
            color=INK, elinewidth=0.8)
ax.axvline(0, color=MUTED, lw=0.8)
for yi, v in enumerate(d):
    ax.text(58, yi, "0.0" if abs(v) < 0.05 else f"{v:+.1f}", va="center", ha="right", fontsize=7.5, color=INK)
ax.set_xlim(-65, 60)
ax.set_xlabel("Silicone minus saline (percentage points)")
ax.set_title("B. Difference", loc="left")
ax.axhline(2.5, color=MUTED, lw=0.5, ls=":"); ax.axhline(6.5, color=MUTED, lw=0.5, ls=":")
ax.axhline(8.5, color=MUTED, lw=0.5, ls=":")
grid(ax)
fig.suptitle("Specific complication labels in silicone and saline reports",
             x=0.0, ha="left", fontsize=10, fontweight="bold", y=1.05)
d4 = t3[["Measure"] + [f"{g} {s}" for g in GROUPS for s in ["n", "N", "%", "95% CI low", "95% CI high"]]
        + ["Difference (pp)", "Difference 95% CI low", "Difference 95% CI high"]]
save(fig, "Figure4_specific_complications", d4, "Specific complication labels in silicone and saline reports")

# =====================================================================
# Figure 5: identification method comparison
# =====================================================================
t4 = T["T4_identification_methods"]
methods = [("CODE", "Patient-problem codes"), ("DEVCODE", "Device-problem codes*"),
           ("REASON", "Reason-for-reoperation statement"), ("COMBINED", "Primary (codes + statement)"),
           ("ANYTEXT", "Keyword anywhere in narrative*")]
fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.0), sharey=True, gridspec_kw={"wspace": 0.1})
rows5 = []
for ax, outcome in zip(axes, ["Any mechanical complication", "Any biological complication"]):
    sub = t4[t4["Measure"] == outcome].set_index("Method")
    mlist = [m for m in methods if m[0] in sub.index]
    y = np.arange(len(methods))
    for g, mk in zip(GROUPS, ["o", "s"]):
        for yi, (m, name) in enumerate(methods):
            if m not in sub.index:
                continue
            v = sub.loc[m, f"{g} %"]
            ax.plot(v, yi, mk, ms=5.5, color=COL[g], label=g if yi == 0 else None, zorder=3)
            ax.text(v, yi + (-0.3 if g == "Silicone" else 0.42), f"{v:.0f}", ha="center", fontsize=7,
                    color=COL[g] if False else MUTED)
            rows5.append({"Outcome": outcome, "Method": name, "Group": g, "n": sub.loc[m, f"{g} n"],
                          "N": sub.loc[m, f"{g} N"], "%": v,
                          "95% CI low": sub.loc[m, f"{g} 95% CI low"], "95% CI high": sub.loc[m, f"{g} 95% CI high"]})
    for yi, (m, name) in enumerate(methods):
        if m not in sub.index:
            ax.text(2, yi, "not applicable", fontsize=7.5, color=MUTED, va="center")
    ax.set_yticks(y, [n for _, n in methods]); ax.invert_yaxis()
    ax.set_xlim(-2, 100); ax.set_ylim(len(methods) - 0.3, -0.8)
    ax.set_xlabel("Reports in group (%)")
    ax.set_title("A. Any mechanical complication" if "mechanical" in outcome else "B. Any biological complication",
                 loc="left")
    grid(ax)
axes[0].legend(frameon=False, loc="upper left", bbox_to_anchor=(0.0, 1.2), ncol=2)
fig.suptitle("Complications identified by each information source",
             x=0.0, ha="left", fontsize=10, fontweight="bold", y=1.1)
save(fig, "Figure5_identification_methods", pd.DataFrame(rows5),
     "Complications identified by each information source")

# =====================================================================
# Figure 6: manufacturer groups
# =====================================================================
t6 = T["T6_manufacturer_groups"]
mgs = ["Allergan", "Mentor", "Sientra / Tiger Aesthetics", "Establishment Labs", "Ideal Implant", "Other",
       "Not reported"]
fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.4), gridspec_kw={"width_ratios": [1.1, 1], "wspace": 0.9})
ax = axes[0]
rows6 = []
y = np.arange(len(mgs))
for i, g in enumerate(GROUPS):
    for yi, mg in enumerate(mgs):
        s = t6[(t6["Manufacturer group"] == mg) & (t6["Group"] == g)]
        if s.empty or s["Reports"].iloc[0] < 30:
            continue
        v = s["Reason statement %"].iloc[0]
        yy = yi + (i - 0.5) * 0.38
        ax.barh(yy, v, height=0.35, color=COL[g], label=g if yi == 0 else None)
        ax.text(v + 1.5, yy, f"{v:.0f}% (n = {int(s['Reports'].iloc[0]):,})", va="center", fontsize=7, color=INK)
        rows6.append({"Panel": "A", "Manufacturer group": mg, "Group": g, "Reports": int(s["Reports"].iloc[0]),
                      "Measure": "Reason statement present", "%": v,
                      "95% CI low": s["Reason statement 95% CI low"].iloc[0],
                      "95% CI high": s["Reason statement 95% CI high"].iloc[0]})
ax.set_yticks(y, mgs); ax.invert_yaxis()
ax.set_xlim(0, 135); ax.set_xticks([0, 25, 50, 75, 100])
ax.set_xlabel("Reports with a reason-for-reoperation\nstatement (%)")
ax.set_title("A. Statement use by manufacturer", loc="left")
grid(ax)
ax.legend(frameon=False, loc="upper left", bbox_to_anchor=(-0.6, 1.2), ncol=2)
ax = axes[1]
pairs = [("Allergan", "Mechanical"), ("Mentor", "Mechanical"), ("Allergan", "Biological"), ("Mentor", "Biological")]
y = np.arange(len(pairs))
for i, g in enumerate(GROUPS):
    for yi, (mg, outc) in enumerate(pairs):
        s = t6[(t6["Manufacturer group"] == mg) & (t6["Group"] == g)].iloc[0]
        v, lo, hi = s[f"{outc} %"], s[f"{outc} 95% CI low"], s[f"{outc} 95% CI high"]
        yy = yi + (i - 0.5) * 0.38
        ax.barh(yy, v, height=0.35, color=COL[g])
        ax.errorbar(v, yy, xerr=[[v - lo], [hi - v]], fmt="none", ecolor=INK, elinewidth=0.7, capsize=1.5)
        ax.text(v + 2, yy, f"{v:.1f}%", va="center", fontsize=7, color=INK)
        rows6.append({"Panel": "B", "Manufacturer group": mg, "Group": g, "Reports": int(s["Reports"]),
                      "Measure": outc, "%": v, "95% CI low": lo, "95% CI high": hi})
ax.set_yticks(y, [f"{mg}, {o.lower()}" for mg, o in pairs]); ax.invert_yaxis()
ax.set_xlim(0, 100); ax.set_xlabel("Reports in group (%)")
ax.set_title("B. Within the two largest manufacturers", loc="left")
grid(ax)
fig.suptitle("Reporting by manufacturer group", x=0.0, ha="left", fontsize=10, fontweight="bold", y=1.1)
save(fig, "Figure6_manufacturer_groups", pd.DataFrame(rows6), "Reporting by manufacturer group")

# =====================================================================
# Figure 7: sensitivity analyses
# =====================================================================
t7 = pd.read_csv(TABLES / "T7_sensitivity_analyses.csv")
names = list(dict.fromkeys(t7["Analysis"]))
fig, axes = plt.subplots(1, 2, figsize=(7.4, 4.0), sharey=True, gridspec_kw={"wspace": 0.15})
for ax, outcome, xl in [(axes[0], "Mechanical", (-35, -15)), (axes[1], "Biological", (25, 45))]:
    s = t7[t7["Outcome"] == outcome].set_index("Analysis").loc[names]
    y = np.arange(len(names))
    colors = [INK if "(secondary)" not in n else MUTED for n in names]
    for yi, (n, r) in enumerate(s.iterrows()):
        ax.errorbar(r["Difference (pp)"], yi, xerr=[[r["Difference (pp)"] - r["Difference 95% CI low"]],
                                                    [r["Difference 95% CI high"] - r["Difference (pp)"]]],
                    fmt="D" if yi == 0 else "o", ms=4.5, color=colors[yi], elinewidth=0.8)
        ax.text(xl[1] - 0.3, yi, f"{r['Difference (pp)']:.1f}", va="center", ha="right", fontsize=7, color=MUTED)
    ax.axvline(s.iloc[0]["Difference (pp)"], color=GRID, lw=1, zorder=0)
    ax.set_xlim(*xl)
    ax.set_xlabel("Silicone minus saline (percentage points)")
    ax.set_title(f"{'A' if outcome == 'Mechanical' else 'B'}. Any {outcome.lower()} complication", loc="left")
    grid(ax)
axes[0].set_yticks(np.arange(len(names)), [n.replace(" (secondary)", "*") for n in names])
axes[0].invert_yaxis()
fig.suptitle("Sensitivity of the silicone-saline differences", x=0.0, ha="left",
             fontsize=10, fontweight="bold", y=1.0)
save(fig, "Figure7_sensitivity_analyses", t7, "Sensitivity of the silicone-saline differences")

(FIGURES / "figure_manifest.json").write_text(json.dumps(manifest, indent=2))
print("Figures written:", ", ".join(manifest))
