"""
Step 17: How many labels and codes one report carries (answers the TA's question on
multiple codes per report). Reads the classified dataset written by step 03.

Output: results/tables/T1b_codes_and_labels_per_report.csv
"""
import pandas as pd

from config import PROCESSED, TABLES, LABEL
from stats_utils import wilson

d = pd.read_csv(PROCESSED / f"classified_dataset_{LABEL}.csv", low_memory=False,
                usecols=["IMPLANT_TYPE", "IN_COMPARISON", "N_PROBLEM_CODES", "N_CLINICAL_PROBLEM_CODES",
                         "COMBINED__MECHANICAL", "COMBINED__BIOLOGICAL"])
d = d[d["IN_COMPARISON"] == 1]
rows = []
for g in ("Silicone", "Saline"):
    x = d[d["IMPLANT_TYPE"] == g]
    n = len(x)
    for name, mask in [("Two or more patient-problem codes", x["N_PROBLEM_CODES"] >= 2),
                       ("Two or more clinical patient-problem codes", x["N_CLINICAL_PROBLEM_CODES"] >= 2),
                       ("Both mechanical and biological (main classification)",
                        (x["COMBINED__MECHANICAL"] == 1) & (x["COMBINED__BIOLOGICAL"] == 1))]:
        k = int(mask.sum()); lo, hi = wilson(k, n)
        rows.append({"Group": g, "Measure": name, "n": k, "N": n, "%": round(100 * k / n, 1),
                     "95% CI": f"{100 * lo:.1f} to {100 * hi:.1f}"})
    rows.append({"Group": g, "Measure": "Median patient-problem codes per report",
                 "n": float(x["N_PROBLEM_CODES"].median()), "N": n, "%": None, "95% CI": ""})
out = pd.DataFrame(rows)
out.to_csv(TABLES / "T1b_codes_and_labels_per_report.csv", index=False)
print(out.to_string(index=False))
