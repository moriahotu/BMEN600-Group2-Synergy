"""
Step 4: Descriptive and inferential comparisons, 2020 to 2025.

Every percentage uses the number of reports in the stated group as its
denominator. All shares are shares of submitted MAUDE reports. They are not
incidence, prevalence or risk among implant recipients.

Comparison set: reports with a single implant group (Silicone or Saline) and
at least one patient-problem code (IN_COMPARISON = 1).

Statistics
  * 95% Wilson score intervals for single proportions.
  * Silicone minus saline differences in percentage points with Newcombe
    hybrid score intervals.
  * Ratios of reporting proportions (silicone / saline) with log-scale intervals.
  * Pearson chi-square tests (Fisher's exact test when an expected count < 5),
    with Holm adjustment within each family of comparisons.
  * Annual change: Cochran-Armitage test for linear trend within each group,
    and a likelihood-ratio test for a group-by-year interaction in a logistic
    model (does the silicone-saline difference change across years?).
  * Mantel-Haenszel weighted risk difference adjusted for manufacturer and year.

Reports are not fully independent (one patient may generate a report for
each breast, and reporting practice clusters by manufacturer). Intervals and
p values therefore describe sampling variability among reports only and are
likely to be too narrow. Step 5 tests how the main differences change when
probable paired reports are collapsed.

Outputs: results/tables/T*.csv and results/tables/Statistical_Tables_2020-2025.xlsx
"""

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy import stats

from config import PROCESSED, TABLES, LABEL, GROUPS, YEARS
from stats_utils import wilson, newcombe, proportion_ratio, chi2_2x2, holm, cohens_h

df = pd.read_csv(PROCESSED / f"classified_dataset_{LABEL}.csv", dtype=str, keep_default_na=False)
cmp_ = df[df["IN_COMPARISON"] == "1"].copy()
binary_cols = [c for c in cmp_.columns if "__" in c] + [
    "REASON_STATEMENT", "REASON_INFORMATIVE", "REASON_UNINFORMATIVE", "REASON_UNCERTAIN",
    "NARRATIVE_SIDE_OR_BILATERAL", "NARRATIVE_MAMMOGRAM", "NARRATIVE_PRESENT",
    "DEVICE_RETURNED_TO_MFR", "DEVICE_EVALUATED_BY_MFR", "FILL_NAME_CONFLICT", "EXPANDER_BY_NAME"]
binary_cols = [c for c in binary_cols if c in cmp_ and not c.endswith("_TEXT")]
for c in binary_cols:
    cmp_[c] = pd.to_numeric(cmp_[c], errors="coerce").fillna(0).astype(int)
for c in ["PATIENT_AGE_YEARS", "IMPLANT_DURATION_YEARS", "IMPLANT_YEAR", "SUPPLEMENT_COUNT"]:
    cmp_[c] = pd.to_numeric(cmp_[c], errors="coerce")
cmp_.to_pickle(PROCESSED / "comparison_set.pkl")

N = cmp_["IMPLANT_TYPE"].value_counts().reindex(GROUPS)
is_g = {g: cmp_["IMPLANT_TYPE"].eq(g) for g in GROUPS}

PRETTY = {
    "MECHANICAL": "Any mechanical complication", "BIOLOGICAL": "Any biological complication",
    "RUPTURE": "Rupture", "DEFLATION": "Deflation", "LEAK": "Leak",
    "CAPSULAR_CONTRACTURE": "Capsular contracture", "INFECTION": "Infection", "PAIN": "Pain",
    "OTHER_LOCAL_BIOLOGICAL": "Seroma, hematoma or granuloma",
    "SYSTEMIC_SYMPTOMS": "Systemic symptoms", "LYMPHOMA_OR_ALCL": "Lymphoma or BIA-ALCL",
    "FAILURE_OF_IMPLANT": "Failure of Implant code (unclassified)",
    "DEFORMITY": "Deformity/Disfigurement code (unclassified)",
}


def compare(col, data=None, label=None):
    data = cmp_ if data is None else data
    row = {"Measure": label or col}
    k, n = {}, {}
    for g in GROUPS:
        m = data["IMPLANT_TYPE"].eq(g)
        n[g] = int(m.sum())
        k[g] = int(data.loc[m, col].sum())
        lo, hi = wilson(k[g], n[g])
        row[f"{g} n"] = k[g]
        row[f"{g} N"] = n[g]
        row[f"{g} %"] = 100 * k[g] / n[g]
        row[f"{g} 95% CI low"] = 100 * lo
        row[f"{g} 95% CI high"] = 100 * hi
    d, dlo, dhi = newcombe(k["Silicone"], n["Silicone"], k["Saline"], n["Saline"])
    r, rlo, rhi = proportion_ratio(k["Silicone"], n["Silicone"], k["Saline"], n["Saline"])
    chi, p, emin, test = chi2_2x2(k["Silicone"], n["Silicone"], k["Saline"], n["Saline"])
    row.update({"Difference (pp)": 100 * d, "Difference 95% CI low": 100 * dlo,
                "Difference 95% CI high": 100 * dhi, "Ratio (silicone/saline)": r,
                "Ratio 95% CI low": rlo, "Ratio 95% CI high": rhi,
                "Cohen's h": cohens_h(k["Silicone"] / n["Silicone"], k["Saline"] / n["Saline"]),
                "Test": test, "Chi-square": chi, "p": p, "Minimum expected count": emin})
    return row


def finish(rows, family_holm=True):
    t = pd.DataFrame(rows)
    if family_holm and "p" in t:
        t["p (Holm)"] = holm(t["p"].values)
    return t


def fmt(t):
    """Round for presentation copies; the unrounded CSV is kept as well."""
    t = t.copy()
    for c in t.columns:
        if t[c].dtype.kind == "f":
            if c.startswith("p"):
                t[c] = t[c].apply(lambda v: "" if pd.isna(v) else ("<0.001" if v < 0.001 else f"{v:.3f}"))
            elif "Ratio" in c or "Cohen" in c:
                t[c] = t[c].round(2)
            else:
                t[c] = t[c].round(1)
    return t


tables = {}

# ------------------------------------------------------------------ T1
rows = []


def add(char, cat, values):
    rows.append({"Characteristic": char, "Category": cat, **values})


def count_row(char, cat, mask):
    add(char, cat, {g: f"{int((mask & is_g[g]).sum()):,} ({100 * (mask & is_g[g]).sum() / N[g]:.1f}%)"
                    for g in GROUPS})


add("Reports", "", {g: f"{N[g]:,}" for g in GROUPS})
for y in YEARS:
    count_row("Year received", y, cmp_["REPORT_YEAR"].eq(y))
for code, name in [("M", "Manufacturer"), ("P", "Voluntary (patient, health professional or other)"),
                   ("U", "User facility")]:
    count_row("Report source", name, cmp_["REPORT_SOURCE_CODE"].eq(code))
for code, name in [("IN", "Injury"), ("M", "Malfunction"), ("D", "Death"), ("O", "Other"), ("", "Not reported")]:
    count_row("Event type", name, cmp_["EVENT_TYPE"].eq(code))
for mg in ["Allergan", "Mentor", "Sientra / Tiger Aesthetics", "Establishment Labs", "Ideal Implant",
           "Other", "Multiple", "Not reported"]:
    count_row("Manufacturer group", mg, cmp_["MFR_GROUP"].eq(mg))
for sx in ["Female", "Male", "Unknown", "Not reported"]:
    count_row("Patient sex", sx, cmp_["PATIENT_SEX"].eq(sx))
for col, name in [("PATIENT_AGE_YEARS", "Patient age, years"),
                  ("IMPLANT_DURATION_YEARS", "Implant duration at removal, years")]:
    vals = {}
    for g in GROUPS:
        v = cmp_.loc[is_g[g], col].dropna()
        vals[g] = f"{v.median():.0f} ({v.quantile(.25):.0f} to {v.quantile(.75):.0f}); n = {len(v):,}"
    add(name, "Median (IQR); reports with value", vals)
    count_row(name, "Not reported", cmp_[col].isna())
count_row("Narrative", "Any narrative text", cmp_["NARRATIVE_PRESENT"].eq(1))
count_row("Narrative", "Reason-for-reoperation statement present", cmp_["REASON_STATEMENT"].eq(1))
count_row("Narrative", "Statement gives a reason", cmp_["REASON_INFORMATIVE"].eq(1))
count_row("Narrative", "Refers to one side or a bilateral case", cmp_["NARRATIVE_SIDE_OR_BILATERAL"].eq(1))
count_row("Narrative", "Mentions mammography", cmp_["NARRATIVE_MAMMOGRAM"].eq(1))
count_row("Device", "Returned to manufacturer", cmp_["DEVICE_RETURNED_TO_MFR"].eq(1))
count_row("Device", "Evaluated by manufacturer", cmp_["DEVICE_EVALUATED_BY_MFR"].eq(1))
count_row("Report history", "At least one supplemental report", cmp_["SUPPLEMENT_COUNT"].gt(0))
tables["T1_dataset_characteristics"] = pd.DataFrame(rows)

# ------------------------------------------------------------------ T2 primary
t2 = finish([compare("COMBINED__MECHANICAL", label=PRETTY["MECHANICAL"]),
             compare("COMBINED__BIOLOGICAL", label=PRETTY["BIOLOGICAL"])])
tables["T2_primary_mechanical_biological"] = t2

cat_rows = []
cats = ["Mechanical only", "Biological only", "Mechanical and biological",
        "Neither (other reported problem)", "Not classifiable (no informative reason or clinical code)"]
for c in cats:
    cmp_[f"_cat_{c}"] = cmp_["PRIMARY_CATEGORY"].eq(c).astype(int)
    cat_rows.append(compare(f"_cat_{c}", label=c))
t2b = finish(cat_rows)
chi_all = stats.chi2_contingency(pd.crosstab(cmp_["PRIMARY_CATEGORY"], cmp_["IMPLANT_TYPE"]).values)
t2b.attrs["note"] = f"5 x 2 chi-square = {chi_all[0]:.1f}, df = {chi_all[2]}, p = {chi_all[1]:.3g}"
tables["T2b_mutually_exclusive_categories"] = t2b

# ------------------------------------------------------------------ T3 detailed labels
labs = ["RUPTURE", "DEFLATION", "LEAK", "CAPSULAR_CONTRACTURE", "INFECTION", "PAIN",
        "OTHER_LOCAL_BIOLOGICAL", "SYSTEMIC_SYMPTOMS", "LYMPHOMA_OR_ALCL"]
t3 = finish([compare(f"COMBINED__{l}", label=PRETTY[l]) for l in labs]
            + [compare("CODE__FAILURE_OF_IMPLANT", label=PRETTY["FAILURE_OF_IMPLANT"]),
               compare("CODE__DEFORMITY", label=PRETTY["DEFORMITY"])])
tables["T3_detailed_categories"] = t3

# Top 10 coded patient problems (midterm Figure 1, updated)
pcode = cmp_["PATIENT_PROBLEM_CODES"].str.split(";").explode()
pcode = pcode[(pcode != "") & ~pcode.isin(["4580", "4581", "4582"])]
top = pcode.value_counts().head(10).index
pdict = pd.read_csv(PROCESSED / "patient_problem_codes_used.csv", dtype=str).set_index("PROBLEM_CODE")["PROBLEM_DESCRIPTION"]
codes_sets = cmp_["PATIENT_PROBLEM_CODES"].str.split(";").apply(set)
t3b = []
for c in top:
    cmp_[f"_pc_{c}"] = codes_sets.apply(lambda s: int(c in s))
    t3b.append({"Code": c, **compare(f"_pc_{c}", label=pdict.get(c, c))})
tables["T3b_top10_patient_problem_codes"] = finish(t3b)

# ------------------------------------------------------------------ T4 layers
lay = []
for lab in ["MECHANICAL", "BIOLOGICAL"] + labs:
    for m in ["CODE", "REASON", "REASON_EXPANDED", "DEVCODE", "COMBINED", "EXTENDED", "ANYTEXT"]:
        col = f"{m}__{lab}"
        if col not in cmp_ or (m == "CODE" and lab in ("DEFLATION", "LEAK")):
            continue
        r = compare(col, label=PRETTY.get(lab, lab))
        r["Method"] = m
        lay.append(r)
t4 = pd.DataFrame(lay)
t4 = t4[["Measure", "Method"] + [c for c in t4.columns if c not in ("Measure", "Method")]]
tables["T4_identification_methods"] = t4

# Coded Failure of Implant: what does the reason statement say?
cross = []
for g in GROUPS:
    sub = cmp_[is_g[g]]
    f = sub[sub["CODE__FAILURE_OF_IMPLANT"].eq(1)]
    for col, name in [("REASON_STATEMENT", "Reason statement present"),
                      ("REASON_INFORMATIVE", "Statement gives a reason"),
                      ("REASON__MECHANICAL", "Reason statement names a mechanical cause"),
                      ("REASON__RUPTURE", "Reason statement: rupture"),
                      ("REASON__DEFLATION", "Reason statement: deflation"),
                      ("DEVCODE__MECHANICAL", "Device-problem code: mechanical")]:
        k = int(f[col].sum()); n = len(f); lo, hi = wilson(k, n)
        cross.append({"Group": g, "Subset": "Coded Failure of Implant (1924)", "Measure": name,
                      "n": k, "N": n, "%": 100 * k / n, "95% CI low": 100 * lo, "95% CI high": 100 * hi})
    m = sub[sub["COMBINED__MECHANICAL"].eq(1)]
    for col, name in [("CODE__RUPTURE", "Coded Rupture (2208)"),
                      ("CODE__FAILURE_OF_IMPLANT", "Coded Failure of Implant (1924)"),
                      ("DEVCODE__MECHANICAL", "Mechanical device-problem code")]:
        k = int(m[col].sum()); n = len(m); lo, hi = wilson(k, n)
        cross.append({"Group": g, "Subset": "Mechanical complication by the primary classification",
                      "Measure": name, "n": k, "N": n, "%": 100 * k / n,
                      "95% CI low": 100 * lo, "95% CI high": 100 * hi})
tables["T4b_codes_versus_reason_text"] = pd.DataFrame(cross)

# ------------------------------------------------------------------ T5 annual
ann = []
for y in YEARS:
    for g in GROUPS:
        sub = cmp_[cmp_["REPORT_YEAR"].eq(y) & is_g[g]]
        r = {"Year": y, "Group": g, "Reports": len(sub)}
        for col, name in [("COMBINED__MECHANICAL", "Mechanical"), ("COMBINED__BIOLOGICAL", "Biological"),
                          ("COMBINED__RUPTURE", "Rupture"), ("COMBINED__DEFLATION", "Deflation"),
                          ("COMBINED__CAPSULAR_CONTRACTURE", "Capsular contracture"),
                          ("REASON_STATEMENT", "Reason statement present"),
                          ("REASON_INFORMATIVE", "Statement gives a reason"),
                          ("CODE__FAILURE_OF_IMPLANT", "Failure of Implant code")]:
            k = int(sub[col].sum()); lo, hi = wilson(k, len(sub))
            r[f"{name} n"] = k; r[f"{name} %"] = 100 * k / len(sub)
            r[f"{name} 95% CI low"] = 100 * lo; r[f"{name} 95% CI high"] = 100 * hi
        ann.append(r)
t5 = pd.DataFrame(ann)
tables["T5_annual_by_group"] = t5

ydiff = []
for y in YEARS:
    sub = cmp_[cmp_["REPORT_YEAR"].eq(y)]
    for col, name in [("COMBINED__MECHANICAL", "Mechanical"), ("COMBINED__BIOLOGICAL", "Biological")]:
        r = compare(col, data=sub, label=name)
        r["Year"] = y
        ydiff.append(r)
t5b = pd.DataFrame(ydiff)
tables["T5b_annual_differences"] = t5b[["Year"] + [c for c in t5b.columns if c != "Year"]]


def cochran_armitage(k, n, x):
    k, n, x = map(np.asarray, (k, n, x))
    p = k.sum() / n.sum()
    t = np.sum(x * (k - n * p))
    var = p * (1 - p) * (np.sum(n * x ** 2) - np.sum(n * x) ** 2 / n.sum())
    z = t / np.sqrt(var)
    return z, 2 * stats.norm.sf(abs(z))


trend = []
cmp_["YEAR_NUM"] = cmp_["REPORT_YEAR"].astype(int)
for col, name in [("COMBINED__MECHANICAL", "Mechanical"), ("COMBINED__BIOLOGICAL", "Biological")]:
    for g in GROUPS:
        sub = t5[t5["Group"] == g]
        z, p = cochran_armitage(sub[f"{name} n"], sub["Reports"], sub["Year"].astype(int))
        first, last = sub.iloc[0][f"{name} %"], sub.iloc[-1][f"{name} %"]
        trend.append({"Outcome": name, "Group": g, "Test": "Cochran-Armitage linear trend",
                      "2020 %": first, "2025 %": last, "Range of annual %": f"{sub[f'{name} %'].min():.1f} to {sub[f'{name} %'].max():.1f}",
                      "Statistic (z)": z, "p": p})
    d = cmp_[["YEAR_NUM", "IMPLANT_TYPE", col]].rename(columns={col: "y"})
    full = smf.glm("y ~ C(IMPLANT_TYPE) * C(YEAR_NUM)", d, family=sm.families.Binomial()).fit()
    red = smf.glm("y ~ C(IMPLANT_TYPE) + C(YEAR_NUM)", d, family=sm.families.Binomial()).fit()
    lr = 2 * (full.llf - red.llf); dfree = full.df_model - red.df_model
    trend.append({"Outcome": name, "Group": "Both", "Test": "Group x year interaction (logistic, likelihood ratio)",
                  "Statistic (chi-square)": lr, "df": dfree, "p": stats.chi2.sf(lr, dfree)})
t5c = pd.DataFrame(trend)
t5c["p (Holm)"] = holm(t5c["p"].values)
tables["T5c_trend_tests"] = t5c

# ------------------------------------------------------------------ T6 manufacturers
mf = []
for mg, sub in cmp_.groupby("MFR_GROUP"):
    for g in GROUPS + ["All"]:
        s2 = sub if g == "All" else sub[sub["IMPLANT_TYPE"].eq(g)]
        if len(s2) == 0:
            continue
        r = {"Manufacturer group": mg, "Group": g, "Reports": len(s2),
             "Share of group's reports %": 100 * len(s2) / (len(cmp_) if g == "All" else N[g])}
        for col, name in [("REASON_STATEMENT", "Reason statement"), ("REASON_INFORMATIVE", "Statement gives a reason"),
                          ("COMBINED__MECHANICAL", "Mechanical"), ("COMBINED__BIOLOGICAL", "Biological"),
                          ("CODE__FAILURE_OF_IMPLANT", "Failure of Implant code")]:
            k = int(s2[col].sum()); lo, hi = wilson(k, len(s2))
            r[f"{name} %"] = 100 * k / len(s2); r[f"{name} 95% CI low"] = 100 * lo; r[f"{name} 95% CI high"] = 100 * hi
        mf.append(r)
t6 = pd.DataFrame(mf).sort_values(["Reports"], ascending=False)
tables["T6_manufacturer_groups"] = t6

within = []
for mg in ["Allergan", "Mentor"]:
    sub = cmp_[cmp_["MFR_GROUP"].eq(mg)]
    for col, name in [("COMBINED__MECHANICAL", "Mechanical"), ("COMBINED__BIOLOGICAL", "Biological")]:
        r = compare(col, data=sub, label=name)
        r["Manufacturer group"] = mg
        within.append(r)


MIN_STRATUM = 100   # each implant group must have at least this many reports in a stratum


def mh_risk_difference(data, col, strata):
    """Mantel-Haenszel weighted risk difference (silicone - saline).

    Stratum weights are n1*n0/(n1+n0). The variance sums the binomial variances
    of the stratum differences with the same weights, which is appropriate when
    every stratum is large (the smallest stratum used here has hundreds of reports;
    strata with fewer than MIN_STRATUM reports in either group are skipped; the
    number of strata used and the reports they contain are returned)."""
    num = den = var_num = 0.0
    used = 0
    n_used = 0
    for _, s in data.groupby(strata):
        a = s.loc[s["IMPLANT_TYPE"].eq("Silicone"), col]
        b = s.loc[s["IMPLANT_TYPE"].eq("Saline"), col]
        n1, n0 = len(a), len(b)
        if n1 < MIN_STRATUM or n0 < MIN_STRATUM:
            continue
        used += 1
        n_used += n1 + n0
        x1, x0 = a.sum(), b.sum()
        nt = n1 + n0
        w = n1 * n0 / nt
        num += w * (x1 / n1 - x0 / n0)
        den += w
        var_num += w ** 2 * (x1 * (n1 - x1) / n1 ** 3 + x0 * (n0 - x0) / n0 ** 3)
    rd = num / den
    se = np.sqrt(var_num) / den
    return rd, rd - 1.96 * se, rd + 1.96 * se, used, n_used


for col, name in [("COMBINED__MECHANICAL", "Mechanical"), ("COMBINED__BIOLOGICAL", "Biological")]:
    for strata, sname in [(["REPORT_YEAR"], "year"), (["MFR_GROUP"], "manufacturer group"),
                          (["MFR_GROUP", "REPORT_YEAR"], "manufacturer group and year")]:
        rd, lo, hi, used, n_used = mh_risk_difference(cmp_, col, strata)
        within.append({"Measure": name, "Manufacturer group": f"All, Mantel-Haenszel adjusted for {sname}",
                       "Difference (pp)": 100 * rd, "Difference 95% CI low": 100 * lo,
                       "Difference 95% CI high": 100 * hi, "Strata used": used,
                       "Reports in strata used": n_used})
t6b = pd.DataFrame(within)
t6b = t6b[["Manufacturer group", "Measure"] + [c for c in t6b.columns if c not in ("Manufacturer group", "Measure")]]
tables["T6b_within_manufacturer_and_adjusted"] = t6b

# ------------------------------------------------------------------ write
with pd.ExcelWriter(TABLES / f"Statistical_Tables_{LABEL}.xlsx") as xw:
    for name, t in tables.items():
        t.to_csv(TABLES / f"{name}.csv", index=False)
        fmt(t).to_excel(xw, sheet_name=name[:31], index=False)
        if "note" in t.attrs:
            (TABLES / f"{name}_note.txt").write_text(t.attrs["note"] + "\n")
pd.to_pickle(tables, PROCESSED / "tables.pkl")
for name in ["T2_primary_mechanical_biological", "T3_detailed_categories", "T5c_trend_tests",
             "T6b_within_manufacturer_and_adjusted"]:
    print(f"\n== {name}")
    print(fmt(tables[name]).to_string(index=False, max_colwidth=40))
print(t2b.attrs.get("note"))
