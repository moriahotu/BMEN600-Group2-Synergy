"""
Step 5: Sensitivity analyses for the primary silicone-saline differences.

Each analysis recomputes the share of reports with any mechanical and any
biological complication in each group and the silicone minus saline
difference (Newcombe 95% interval). Analyses S1 to S8 follow the midterm plan
or test a documented data-quality issue. S9 to S11 use secondary layers that
are not approved for the primary analysis.

S0  Primary analysis (approved layered classification, all compared reports)
S1  Manufacturers that use the reason statement consistently (Allergan and Mentor)
S2  Reports whose reason statement gives a reason
S3  Probable paired reports counted once (same manufacturer group, implant
    group, event date, patient age and set of patient-problem codes; pairs only)
S3b As S3, but the set of patient-problem codes may differ between the two reports
S4  Reports without an uncertain reason statement ("suspected", "possible", ...)
S5  Reports without a product-code / device-name conflict or tissue-expander name
S6  Denominator restricted to reports with at least one clinical problem code
S7  Manufacturer-submitted reports only
S8  Reports received 2022 to 2025 (years in which the reporting-manufacturer field is complete)
S9  Reason statement found with the expanded pattern (secondary)
S10 Extended labels: reason-text infection, pain, seroma/hematoma/granuloma added (secondary)
S11 Mechanical device-problem codes added to the mechanical category (secondary)

Outputs: results/tables/T7_sensitivity_analyses.csv, results/tables/T7b_paired_report_clusters.csv
"""

import numpy as np
import pandas as pd

from config import PROCESSED, TABLES, GROUPS
from stats_utils import wilson, newcombe

c = pd.read_pickle(PROCESSED / "comparison_set.pkl")


def summarize(name, data, mech="COMBINED__MECHANICAL", bio="COMBINED__BIOLOGICAL", note=""):
    rows = []
    for outcome, col in [("Mechanical", mech), ("Biological", bio)]:
        r = {"Analysis": name, "Outcome": outcome, "Note": note}
        k, n = {}, {}
        for g in GROUPS:
            m = data["IMPLANT_TYPE"].eq(g)
            n[g], k[g] = int(m.sum()), int(data.loc[m, col].sum())
            lo, hi = wilson(k[g], n[g])
            r.update({f"{g} N": n[g], f"{g} n": k[g], f"{g} %": 100 * k[g] / n[g],
                      f"{g} 95% CI low": 100 * lo, f"{g} 95% CI high": 100 * hi})
        d, dlo, dhi = newcombe(k["Silicone"], n["Silicone"], k["Saline"], n["Saline"])
        r.update({"Difference (pp)": 100 * d, "Difference 95% CI low": 100 * dlo,
                  "Difference 95% CI high": 100 * dhi})
        rows.append(r)
    return rows


rows = []
rows += summarize("S0 Primary analysis", c)
rows += summarize("S1 Allergan and Mentor reports only", c[c["MFR_GROUP"].isin(["Allergan", "Mentor"])])
rows += summarize("S2 Reason statement gives a reason", c[c["REASON_INFORMATIVE"].eq(1)])

# ---- S3 probable paired reports ----
key_cols = ["MFR_GROUP", "IMPLANT_TYPE", "DATE_OF_EVENT", "PATIENT_AGE_YEARS", "PATIENT_PROBLEM_CODES"]
eligible = (c["DATE_OF_EVENT"].ne("") & c["PATIENT_AGE_YEARS"].notna()
            & c["PATIENT_PROBLEM_CODES"].ne("") & ~c["MFR_GROUP"].isin(["Not reported", "Multiple"]))
c["_cluster"] = np.where(eligible, c[key_cols].astype(str).apply(lambda r: "|".join(map(str, r)), axis=1), c["MDR_REPORT_KEY"])
size = c.groupby("_cluster")["MDR_REPORT_KEY"].transform("size")
c["_pair"] = (eligible & size.eq(2))
clusters = (c[eligible].groupby("_cluster").size().value_counts().sort_index()
            .rename_axis("Reports sharing the matching fields").reset_index(name="Clusters"))
clusters["Reports"] = clusters["Reports sharing the matching fields"] * clusters["Clusters"]
side_in_pairs = c.loc[c["_pair"], "NARRATIVE_SIDE_OR_BILATERAL"].mean()
pairs = c[c["_pair"]].groupby("_cluster")
collapsed = pairs.agg({"IMPLANT_TYPE": "first", "COMBINED__MECHANICAL": "max", "COMBINED__BIOLOGICAL": "max"})
s3 = pd.concat([c[~c["_pair"]][["IMPLANT_TYPE", "COMBINED__MECHANICAL", "COMBINED__BIOLOGICAL"]], collapsed])
n_pairs = len(collapsed)
rows += summarize("S3 Probable paired reports counted once", s3,
                  note=f"{n_pairs:,} probable pairs ({2 * n_pairs:,} reports) collapsed; "
                       f"{100 * side_in_pairs:.1f}% of paired reports mention one side or a bilateral case; "
                       "a pair counts as positive if either report is positive")
clusters.to_csv(TABLES / "T7b_paired_report_clusters.csv", index=False)


# ---- S3b relaxed pairing: problem codes may differ ----
# Midterm feedback asked whether one patient can have two different issues, for example
# rupture on one side and capsular contracture on the other. Such reports would not share
# the same set of problem codes, so S3b drops that field from the matching key.
key_b = ["MFR_GROUP", "IMPLANT_TYPE", "DATE_OF_EVENT", "PATIENT_AGE_YEARS"]
elig_b = (c["DATE_OF_EVENT"].ne("") & c["PATIENT_AGE_YEARS"].notna()
          & ~c["MFR_GROUP"].isin(["Not reported", "Multiple"]))
c["_cluster_b"] = np.where(elig_b, c[key_b].astype(str).apply(lambda r: "|".join(map(str, r)), axis=1),
                           c["MDR_REPORT_KEY"])
size_b = c.groupby("_cluster_b")["MDR_REPORT_KEY"].transform("size")
c["_pair_b"] = elig_b & size_b.eq(2)
pair_b = c[c["_pair_b"]].groupby("_cluster_b")
coll_b = pair_b.agg({"IMPLANT_TYPE": "first", "COMBINED__MECHANICAL": "max", "COMBINED__BIOLOGICAL": "max"})
n_pairs_b = len(coll_b)
diff_codes = int((pair_b["PATIENT_PROBLEM_CODES"].nunique() > 1).sum())
s3b = pd.concat([c[~c["_pair_b"]][["IMPLANT_TYPE", "COMBINED__MECHANICAL", "COMBINED__BIOLOGICAL"]], coll_b])
rows += summarize("S3b Probable pairs, problem codes allowed to differ", s3b,
                  note=f"{n_pairs_b:,} pairs ({2 * n_pairs_b:,} reports); {diff_codes:,} pairs have different "
                       "problem codes; pair positive if either report is positive")

rows += summarize("S4 Excluding uncertain reason statements", c[c["REASON_UNCERTAIN"].eq(0)])
rows += summarize("S5 Excluding product-code/name conflicts and expanders",
                  c[c["FILL_NAME_CONFLICT"].eq(0) & c["EXPANDER_BY_NAME"].eq(0)])
rows += summarize("S6 At least one clinical problem code", c[c["N_CLINICAL_PROBLEM_CODES"].astype(int).gt(0)])
rows += summarize("S7 Manufacturer-submitted reports only", c[c["REPORT_SOURCE_CODE"].eq("M")])
rows += summarize("S8 Reports received 2022 to 2025", c[c["REPORT_YEAR"].isin(["2022", "2023", "2024", "2025"])])

# Secondary layers
c["_mech_x"] = (c["REASON_EXPANDED__MECHANICAL"] | c["CODE__RUPTURE"]).astype(int)
c["_bio_x"] = (c["COMBINED__BIOLOGICAL"] | c["REASON_EXPANDED__CAPSULAR_CONTRACTURE"]).astype(int)
rows += summarize("S9 Expanded reason-statement pattern (secondary)", c, mech="_mech_x", bio="_bio_x")
rows += summarize("S10 Extended text labels (secondary)", c, mech="EXTENDED__MECHANICAL", bio="EXTENDED__BIOLOGICAL")
c["_mech_dev"] = (c["COMBINED__MECHANICAL"] | c["DEVCODE__MECHANICAL"]).astype(int)
rows += summarize("S11 Mechanical device-problem codes added (secondary)", c, mech="_mech_dev")

pd.DataFrame({
    "Measure": ["Reports eligible for matching (all five fields present)", "Probable pairs",
                "Reports in probable pairs", "Reports in clusters of three or more (not collapsed)",
                "Paired reports mentioning one side or a bilateral case (%)",
                "S3b: probable pairs with problem codes allowed to differ",
                "S3b: pairs whose problem codes differ"],
    "Value": [int(eligible.sum()), n_pairs, 2 * n_pairs,
              int((eligible & size.ge(3)).sum()), round(100 * side_in_pairs, 1), n_pairs_b, diff_codes]
}).to_csv(TABLES / "T7c_paired_report_summary.csv", index=False)

t7 = pd.DataFrame(rows)
t7.to_csv(TABLES / "T7_sensitivity_analyses.csv", index=False)
pd.set_option("display.width", 250)
print(t7[["Analysis", "Outcome", "Silicone N", "Silicone %", "Saline N", "Saline %", "Difference (pp)",
          "Difference 95% CI low", "Difference 95% CI high"]].round(1).to_string(index=False))
print(clusters.to_string(index=False))
