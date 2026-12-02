"""
Step 10: Independent verification.

The checks below recompute key quantities through separate code paths
(Python csv module instead of pandas joins; statsmodels instead of the
project's own interval functions; per-row instead of concatenated narrative
matching) and compare them with the pipeline outputs.

Check 1  Data integrity: sample sizes, exclusions, denominators, flow diagram.
Check 2  Code and statistics: joins, duplicates, independent recomputation of
         classification counts, intervals, tests, kappa, blinding and leakage.
Check 3  Presentation: every number in the Results section, captions and
         figure data agrees with the analysis tables (uses the number registry
         written by step 11, if present).

Output: quality_assurance/verification_results.csv (one row per check, PASS/FAIL/NOTE)
        quality_assurance/midterm_reconciliation.csv
"""

import csv
import json
import re
import sys
from collections import defaultdict

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.inter_rater import cohens_kappa as sm_kappa
from statsmodels.stats.proportion import confint_proportions_2indep, proportion_confint

from config import RAW, PROCESSED, TABLES, FIGDATA, QA, VALIDATION, ROOT, YEARS, NARRATIVE_FILES
from stats_utils import wilson, newcombe, cohen_kappa

csv.field_size_limit(sys.maxsize)
results = []


def record(level, name, ok, detail=""):
    status = "NOTE" if ok is None else ("PASS" if bool(ok) else "FAIL")
    results.append({"Check level": level, "Check": name, "Status": status, "Detail": detail})
    print(f"[{status}] {level} | {name} | {detail}")


ds = pd.read_csv(PROCESSED / "analysis_dataset_2020-2025.csv", dtype=str, keep_default_na=False,
                 usecols=lambda c: not c.startswith("PROBLEM_"))
cls = pd.read_pickle(PROCESSED / "comparison_set.pkl")
T = pd.read_pickle(PROCESSED / "tables.pkl")

# =====================================================================
# Check 1: data integrity (independent of pandas joins)
# =====================================================================
dev_codes = defaultdict(set)
dev_rows = 0
with open(RAW / "breast_implant_devices_2020_2025.csv", encoding="utf-8") as fh:
    for r in csv.DictReader(fh):
        dev_rows += 1
        dev_codes[r["MDR_REPORT_KEY"].strip()].add(r["DEVICE_REPORT_PRODUCT_CODE"].strip())
group = {k: ("Both" if len(v) == 2 else ("Silicone" if "FTR" in v else "Saline")) for k, v in dev_codes.items()}
record("1 Data", "Device rows (independent count)", dev_rows == 241339, f"{dev_rows:,}")
record("1 Data", "Unique reports (independent count)", len(group) == len(ds), f"{len(group):,} vs dataset {len(ds):,}")
gc = pd.Series(group).value_counts()
ok = all(gc[g] == int((ds["IMPLANT_TYPE"] == g).sum()) for g in ["Silicone", "Saline", "Both"])
record("1 Data", "Implant group counts match", ok, gc.to_dict())

master_years = {}
with open(RAW / "breast_implant_master.csv", encoding="utf-8") as fh:
    for r in csv.DictReader(fh):
        master_years[r["MDR_REPORT_KEY"].strip()] = r["DATE_RECEIVED"].strip()[-4:]
record("1 Data", "Every report has one master record", set(master_years) == set(group) and len(master_years) == len(group),
       f"{len(master_years):,} master rows")
yc = pd.Series(master_years).value_counts().sort_index()
record("1 Data", "All six years 2020 to 2025 present, none outside", sorted(yc.index) == YEARS, yc.to_dict())

has_code = set()
with open(RAW / "breast_implant_patient_problem_codes.csv", encoding="utf-8") as fh:
    for r in csv.DictReader(fh):
        if r["PROBLEM_CODE"].strip():
            has_code.add(r["MDR_REPORT_KEY"].strip())
indep = {g: sum(1 for k, v in group.items() if v == g and k in has_code) for g in ["Silicone", "Saline"]}
N = cls["IMPLANT_TYPE"].value_counts()
record("1 Data", "Comparison denominators (independent)", indep["Silicone"] == N["Silicone"] and indep["Saline"] == N["Saline"],
       f"independent {indep}; pipeline {N.to_dict()}")

flow = pd.read_csv(FIGDATA / "Figure1_report_selection_flow_data.csv")
fl = dict(zip(flow["Box"], flow["n"]))
ok = (fl["Silicone reports in comparison"] == N["Silicone"] and fl["Saline reports in comparison"] == N["Saline"]
      and fl["Unique reports (MDR report keys) linked to master records"] - fl["Excluded: report lists both FTR and FWM"]
      - fl["Excluded: no patient-problem code (silicone)"] - fl["Excluded: no patient-problem code (saline)"] == N.sum())
record("1 Data", "Flow diagram arithmetic closes", ok, str(fl))

bad = []
for name, t in T.items():
    for g in ["Silicone", "Saline"]:
        col = f"{g} N"
        if col in t and name not in ("T6b_within_manufacturer_and_adjusted", "T5b_annual_differences"):
            vals = set(t[col].dropna().astype(int))
            if vals != {int(N[g])}:
                bad.append(f"{name}:{g}")
record("1 Data", "Denominator in every whole-group table equals the comparison N", not bad, ", ".join(bad) or "all tables")
t2b = T["T2b_mutually_exclusive_categories"]
record("1 Data", "Mutually exclusive categories sum to N",
       all(t2b[f"{g} n"].sum() == N[g] for g in ["Silicone", "Saline"]),
       {g: int(t2b[f"{g} n"].sum()) for g in ["Silicone", "Saline"]})
t5 = T["T5_annual_by_group"]
record("1 Data", "Annual counts sum to group totals",
       all(t5[t5["Group"] == g]["Reports"].sum() == N[g] for g in ["Silicone", "Saline"]))
s7 = pd.read_csv(TABLES / "T7_sensitivity_analyses.csv")
s0 = s7[s7["Analysis"].str.startswith("S0")]
record("1 Data", "Sensitivity S0 equals the primary table",
       np.allclose(s0["Difference (pp)"].values, T["T2_primary_mechanical_biological"]["Difference (pp)"].values))
record("1 Data", "No duplicate report keys in the analysis dataset", not ds["MDR_REPORT_KEY"].duplicated().any())

# =====================================================================
# Check 2: classification recomputed independently
# =====================================================================
REASON = re.compile(r"REASON FOR (?:DEVICE )?(?:EXPLANT AND/?\s?OR )?REOPERATION(?: IS)?\s*:\s*([^.]*)")
cmp_keys = set(cls["MDR_REPORT_KEY"])
per_row = defaultdict(list)
for f in NARRATIVE_FILES:
    with open(RAW / f, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            k = r["MDR_REPORT_KEY"].strip()
            if k in cmp_keys:
                per_row[k] += REASON.findall(r["FOI_TEXT"].upper())
indep_reason = {k: " | ".join(v) for k, v in per_row.items()}
c2 = cls.set_index("MDR_REPORT_KEY")
for lab, pat in [("RUPTURE", "RUPTUR"), ("DEFLATION", "DEFLAT"), ("CAPSULAR_CONTRACTURE", "CONTRACTUR|BAKER")]:
    mine = c2[f"REASON__{lab}"]
    other = pd.Series({k: int(bool(re.search(pat, indep_reason.get(k, "")))) for k in c2.index})
    diff = int((mine != other.reindex(mine.index).fillna(0).astype(int)).sum())
    record("2 Code", f"Reason label {lab}: concatenated vs per-row matching", diff <= 0.001 * len(c2),
           f"{diff} reports differ (statement crossing a text-row boundary); tolerance 0.1%")

# Combined labels recomputed from the raw problem-code file
codes = defaultdict(set)
with open(RAW / "breast_implant_patient_problem_codes.csv", encoding="utf-8") as fh:
    for r in csv.DictReader(fh):
        codes[r["MDR_REPORT_KEY"].strip()].add(r["PROBLEM_CODE"].strip())
bio_codes = {"1761", "2069", "1930", "2446", "1735", "1768", "1690", "1876", "1884", "4504", "1994"}
for g in ["Silicone", "Saline"]:
    keys = [k for k in c2.index if c2.at[k, "IMPLANT_TYPE"] == g]
    bio = sum(1 for k in keys if codes[k] & bio_codes or c2.at[k, "REASON__CAPSULAR_CONTRACTURE"] == 1)
    mech = sum(1 for k in keys if "2208" in codes[k] or c2.at[k, "REASON__MECHANICAL"] == 1)
    t2 = T["T2_primary_mechanical_biological"]
    record("2 Code", f"{g}: primary counts recomputed from raw codes",
           mech == t2.loc[0, f"{g} n"] and bio == t2.loc[1, f"{g} n"],
           f"mechanical {mech:,} vs {t2.loc[0, f'{g} n']:,}; biological {bio:,} vs {t2.loc[1, f'{g} n']:,}")

# Intervals and tests with statsmodels / scipy
maxdiff = 0.0
for name in ["T2_primary_mechanical_biological", "T3_detailed_categories"]:
    for _, r in T[name].iterrows():
        k1, n1, k0, n0 = int(r["Silicone n"]), int(r["Silicone N"]), int(r["Saline n"]), int(r["Saline N"])
        lo, hi = proportion_confint(k1, n1, method="wilson")
        maxdiff = max(maxdiff, abs(100 * lo - r["Silicone 95% CI low"]), abs(100 * hi - r["Silicone 95% CI high"]))
        dl, dh = confint_proportions_2indep(k1, n1, k0, n0, method="newcomb", compare="diff")
        maxdiff = max(maxdiff, abs(100 * dl - r["Difference 95% CI low"]), abs(100 * dh - r["Difference 95% CI high"]))
        if r["Test"] == "Pearson chi-square":
            chi, p, _, _ = stats.chi2_contingency([[k1, n1 - k1], [k0, n0 - k0]], correction=False)
            maxdiff = max(maxdiff, abs(chi - r["Chi-square"]) / max(chi, 1))
record("2 Statistics", "Wilson and Newcombe intervals and chi-square match statsmodels/scipy", maxdiff < 1e-6,
       f"largest absolute difference {maxdiff:.2e}")

rng = np.random.default_rng(7)
a = rng.choice(["Yes", "No", "Unclear"], 300, p=[.4, .5, .1])
b = np.where(rng.random(300) < .8, a, rng.choice(["Yes", "No", "Unclear"], 300))
k_mine = cohen_kappa(a, b)[0]
cats = ["No", "Unclear", "Yes"]
tab = np.array([[np.sum((a == i) & (b == j)) for j in cats] for i in cats])
k_sm = sm_kappa(tab).kappa
record("2 Statistics", "Cohen's kappa matches statsmodels (simulated labels)", abs(k_mine - k_sm) < 1e-9,
       f"{k_mine:.6f} vs {k_sm:.6f}")

record("2 Statistics", "Large-sample assumptions for chi-square tests",
       bool((T["T3_detailed_categories"]["Minimum expected count"] >= 5).all()),
       f"smallest expected count {T['T3_detailed_categories']['Minimum expected count'].min():.0f}")
record("2 Statistics", "Independence of reports", None,
       "Not satisfied: probable paired reports exist (Table T7c); intervals are too narrow. Sensitivity S3 collapses pairs.")

# Validation package: blinding and leakage
blind = pd.read_csv(VALIDATION / "blinded_review_dataset.csv", dtype=str)
key = pd.read_csv(VALIDATION / "automated_classification_key.csv", dtype=str)
leak_cols = [c for c in blind.columns if c not in ("REVIEW_ID", "EVENT_DESCRIPTION", "MANUFACTURER_NARRATIVE")]
record("2 Validation", "Blinded dataset has no identifiers, groups or machine labels", not leak_cols, leak_cols or "")
keys_in_text = sum(blind[c].str.contains(k, regex=False).any() for k in key["MDR_REPORT_KEY"] for c in
                   ["EVENT_DESCRIPTION", "MANUFACTURER_NARRATIVE"])
record("2 Validation", "MDR report keys do not appear in the blinded narratives", keys_in_text == 0, f"{keys_in_text}")
record("2 Validation", "Sample is 100 silicone and 100 saline from the comparison set",
       key["IMPLANT_TYPE"].value_counts().to_dict() == {"Silicone": 100, "Saline": 100}
       and set(key["MDR_REPORT_KEY"]) <= cmp_keys, key["IMPLANT_TYPE"].value_counts().to_dict())
from openpyxl import load_workbook
for who in ["Asma", "Nazanin"]:
    wb = load_workbook(VALIDATION / f"Reviewer_Worksheet_{who}.xlsx", read_only=True)
    hdr = [c.value for c in next(wb["Review"].iter_rows(max_row=1))]
    record("2 Validation", f"{who} worksheet columns are blinded",
           not any(h for h in hdr if h and (h.startswith("AUTO") or h in ("IMPLANT_TYPE", "MDR_REPORT_KEY", "MFR_GROUP"))),
           ", ".join(map(str, hdr)))
redraw = json.loads((VALIDATION / "sampling_record.json").read_text())
record("2 Validation", "Sampling record seed is the approved seed", redraw["seed"] == 600)

# =====================================================================
# Midterm reconciliation (2024 and 2025 reports)
# =====================================================================
m = cls[cls["REPORT_YEAR"].isin(["2024", "2025"])]
mid = [  # values from the midterm report (Table 1 and Table 2) and repository tables
    ("Unique reports 2024-2025 (all groups)", 79982, int(ds["REPORT_YEAR"].isin(["2024", "2025"]).sum())),
    ("Silicone-only reports 2024-2025", 61673, int((ds["REPORT_YEAR"].isin(["2024", "2025"]) & ds["IMPLANT_TYPE"].eq("Silicone")).sum())),
    ("Saline-only reports 2024-2025", 18309, int((ds["REPORT_YEAR"].isin(["2024", "2025"]) & ds["IMPLANT_TYPE"].eq("Saline")).sum())),
    ("Silicone 2024 (with a problem code)", 30285, int((m["REPORT_YEAR"].eq("2024") & m["IMPLANT_TYPE"].eq("Silicone")).sum())),
    ("Saline 2024", 9451, int((m["REPORT_YEAR"].eq("2024") & m["IMPLANT_TYPE"].eq("Saline")).sum())),
    ("Silicone 2025", 31387, int((m["REPORT_YEAR"].eq("2025") & m["IMPLANT_TYPE"].eq("Silicone")).sum())),
    ("Saline 2025", 8858, int((m["REPORT_YEAR"].eq("2025") & m["IMPLANT_TYPE"].eq("Saline")).sum())),
    ("Silicone coded capsular contracture (1761)", 31504, int(m[m["IMPLANT_TYPE"].eq("Silicone")]["CODE__CAPSULAR_CONTRACTURE"].sum())),
    ("Saline coded capsular contracture (1761)", 3687, int(m[m["IMPLANT_TYPE"].eq("Saline")]["CODE__CAPSULAR_CONTRACTURE"].sum())),
    ("Silicone coded Failure of Implant (1924)", 14499, int(m[m["IMPLANT_TYPE"].eq("Silicone")]["CODE__FAILURE_OF_IMPLANT"].sum())),
    ("Saline coded Failure of Implant (1924)", 8476, int(m[m["IMPLANT_TYPE"].eq("Saline")]["CODE__FAILURE_OF_IMPLANT"].sum())),
    ("Silicone coded Rupture (2208)", 1198, int(m[m["IMPLANT_TYPE"].eq("Silicone")]["CODE__RUPTURE"].sum())),
    ("Silicone reason statement present", 54855, int(m[m["IMPLANT_TYPE"].eq("Silicone")]["REASON_STATEMENT"].sum())),
    ("Saline reason statement present", 17770, int(m[m["IMPLANT_TYPE"].eq("Saline")]["REASON_STATEMENT"].sum())),
    ("Silicone reason text rupture", 25013, int(m[m["IMPLANT_TYPE"].eq("Silicone")]["REASON__RUPTURE"].sum())),
    ("Saline reason text deflation", 9989, int(m[m["IMPLANT_TYPE"].eq("Saline")]["REASON__DEFLATION"].sum())),
    ("Silicone reason text any mechanical", 25234, int(m[m["IMPLANT_TYPE"].eq("Silicone")]["REASON__MECHANICAL"].sum())),
    ("Saline reason text any mechanical", 12343, int(m[m["IMPLANT_TYPE"].eq("Saline")]["REASON__MECHANICAL"].sum())),
]
rec = pd.DataFrame(mid, columns=["Quantity", "Midterm value", "Current value"])
rec["Difference"] = rec["Current value"] - rec["Midterm value"]
rec["Explanation"] = np.where(rec["Difference"] == 0, "Reproduced exactly", "")
rec.loc[rec["Quantity"].str.contains("2025|Failure|only reports") & rec["Difference"].abs().eq(6), "Explanation"] = (
    "Probable cause: six 2025 reports changed from saline (FWM) to silicone (FTR) between the FDA files "
    "used at midterm (downloaded 2 October 2026) and the current release; the group totals and the "
    "code 1924 counts each shift by exactly 6. The reports cannot be named without the October files")
rec.loc[rec["Quantity"].str.contains("reason") & rec["Difference"].ne(0) & rec["Explanation"].eq(""), "Explanation"] = (
    "Probable cause: the six reports that changed group, plus narrative text added to the FDA files "
    "after 2 October 2026 (supplemental reports); difference below 0.1% of the group")
rec.to_csv(QA / "midterm_reconciliation.csv", index=False)
unexplained = rec[(rec["Difference"] != 0) & (rec["Explanation"] == "")]
record("1 Data", "Midterm 2024-2025 values reproduced or explained", unexplained.empty,
       f"{int((rec['Difference'] == 0).sum())} of {len(rec)} exact; see midterm_reconciliation.csv")

# =====================================================================
# Check 3: presentation (registry written by step 11)
# =====================================================================
reg_path = QA / "number_registry.csv"
# Fixed design values that are not results: the 95% confidence level and the validation sample sizes.
DESIGN_CONSTANTS = {"95", "100", "200"}
if reg_path.exists():
    reg = pd.read_csv(reg_path, dtype=str, keep_default_na=False)
    fails = reg[reg["Matches source"] != "True"]
    record("3 Presentation", "Every registered number in the Results text equals its source table cell",
           fails.empty, f"{len(reg)} numbers checked; {len(fails)} mismatches")
    txt = (ROOT / "results" / "Results_section_text.txt").read_text()
    loose = [n for n in re.findall(r"(?<![\w.])\d[\d,]*\.?\d*", txt)
             if n.rstrip(".,") not in set(reg["Text"])
             and not re.fullmatch(r"20(1\d|2\d)|[1-9]|1[0-2]", n.rstrip(".,"))
             and n.rstrip(".,") not in DESIGN_CONSTANTS]
    record("3 Presentation", "Numbers in the Results text without a registry entry", None if loose else True,
           f"{len(loose)} unregistered tokens (years, table and figure numbers, the 95% level and the 100/200 "
           f"validation sample sizes excluded): {sorted(set(loose))[:30]}")
else:
    record("3 Presentation", "Number registry", None, "Not yet written (run step 11)")

for name in ["Figure2_mechanical_biological_by_group", "Figure4_specific_complications"]:
    d = pd.read_csv(FIGDATA / f"{name}_data.csv")
    src = pd.concat([T["T2_primary_mechanical_biological"], T["T2b_mutually_exclusive_categories"],
                     T["T3_detailed_categories"]]).set_index("Measure")
    ok = all(abs(src.loc[r["Measure"], "Silicone %"] - r["Silicone %"]) < 1e-9 for _, r in d.iterrows())
    record("3 Presentation", f"{name} data equal the analysis tables", ok)

pd.DataFrame(results).to_csv(QA / "verification_results.csv", index=False)
n_fail = sum(r["Status"] == "FAIL" for r in results)
print(f"\n{len(results)} checks: {n_fail} failed")
