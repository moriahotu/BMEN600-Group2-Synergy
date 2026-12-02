"""
Step 16: Independent recheck of the headline validation numbers with separate,
plain code (no functions shared with step 08). Prints PASS or FAIL for each.
"""
import csv
import json

from config import ROOT, VALIDATION

def rows(p):
    with open(p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))

cons = {r["REVIEW_ID"]: r for r in rows(VALIDATION / "completed" / "consensus_labels.csv")}
key = {r["REVIEW_ID"]: r for r in rows(VALIDATION / "automated_classification_key.csv")}
frame = json.loads((VALIDATION / "sampling_record.json").read_text())["frame_size"]
out = ROOT / "results" / "validation"
perf = rows(out / "classification_performance.csv")
res = []

def mech(r):
    v = [r[x] for x in ("RUPTURE", "DEFLATION", "LEAK")]
    return "Yes" if "Yes" in v else ("Unclear" if "Unclear" in v else "No")

for method in ("COMBINED", "CODE", "DEVCODE"):
    tp = {"Silicone": 0, "Saline": 0}; pos = {"Silicone": 0, "Saline": 0}
    for rid, c in cons.items():
        ref = mech(c)
        if ref != "Yes":
            continue
        g = key[rid]["IMPLANT_TYPE"]
        pos[g] += 1
        tp[g] += int(key[rid][f"AUTO__{method}__MECHANICAL"]) == 1
    w = {g: frame[g] / 100 for g in pos}
    sens = 100 * sum(w[g] * tp[g] for g in pos) / sum(w[g] * pos[g] for g in pos)
    rep = [r for r in perf if r["Label"] == "MECHANICAL" and r["Method"] == method
           and r["Unclear handling"] == "Unclear excluded" and r["Implant group"].startswith("Both")][0]
    ok = abs(sens - float(rep["Sensitivity"])) < 0.051
    res.append(("PASS" if ok else "FAIL", f"Weighted mechanical sensitivity, {method}", f"{sens:.1f} vs {rep['Sensitivity']}"))

# consensus rule
from openpyxl import load_workbook
def sheet(name):
    ws = load_workbook(VALIDATION / "completed" / name, read_only=True)["Review"]
    it = ws.iter_rows(values_only=True)
    head = [str(h).strip().upper().replace(" ", "_") for h in next(it)]
    return {r[0]: dict(zip(head, r)) for r in it if r[0]}
A, N, M = (sheet(f"Reviewer_Worksheet_{n}.xlsx") for n in ("Asma", "Nazanin", "Moriah_adjudicator"))
labs = ["RUPTURE", "DEFLATION", "LEAK", "CAPSULAR_CONTRACTURE", "INFECTION", "PAIN", "OTHER_LOCAL_BIOLOGICAL", "SYSTEMIC_SYMPTOMS"]
bad = 0; n_dis = 0
for rid in A:
    for l in labs:
        a, n, m = (str(x[rid][l]).strip() for x in (A, N, M))
        exp = a if a == n else m
        n_dis += a != n
        bad += cons[rid][l] != exp
res.append(("PASS" if bad == 0 else "FAIL", "Consensus follows the agreement-then-adjudicator rule",
            f"{n_dis} adjudicated labels, {bad} mismatches"))
same = sum(str(A[r][l]).strip() == str(N[r][l]).strip() for r in A for l in labs)
res.append(("NOTE", "Asma and Nazanin identical labels", f"{same} of {len(A) * len(labs)}"))
for s, c, d in res:
    print(f"[{s}] {c}: {d}")
with open(out / "validation_verification.csv", "w", newline="") as f:
    csv.writer(f).writerows([("Status", "Check", "Detail")] + res)
