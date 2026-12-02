"""
Step 15: Build the consensus labels (reference standard) from the three worksheets.

Rule (manual_validation/prespecified_rules.json, recorded before any label was seen)
  1. A label both reviewers gave independently is kept.
  2. Where Asma and Nazanin differ, the adjudicator's label (Moriah) is used.
No separate discussion round was recorded, so every disagreement went straight to
the adjudicator. The adjudicator labelled all 200 reports herself; only her labels
for the disagreements enter the consensus.

Inputs   manual_validation/completed/Reviewer_Worksheet_Asma.xlsx
         manual_validation/completed/Reviewer_Worksheet_Nazanin.xlsx
         manual_validation/completed/Reviewer_Worksheet_Moriah_adjudicator.xlsx
Outputs  manual_validation/completed/consensus_labels.csv
         results/validation/adjudication_log.csv   one row per adjudicated label

Usage:   python code/15_build_consensus.py   (run before step 08)
"""

import importlib.util
import sys

import pandas as pd

from config import ROOT, VALIDATION

spec = importlib.util.spec_from_file_location("va", ROOT / "code" / "08_validation_analysis.py")
va = importlib.util.module_from_spec(spec)
spec.loader.exec_module(va)

files = {w: va.find_file(w) for w in ("asma", "nazanin", "moriah")}
missing = [w for w, f in files.items() if f is None]
if missing:
    sys.exit(f"Missing worksheet(s) in manual_validation/completed: {', '.join(missing)}")
A, N, M = (va.read_sheet(files[w]).set_index("REVIEW_ID") for w in ("asma", "nazanin", "moriah"))
assert set(A.index) == set(N.index) == set(M.index) and len(A) == 200, "REVIEW_ID sets differ"
N, M = N.loc[A.index], M.loc[A.index]

cons = pd.DataFrame(index=A.index)
log = []
for lab in va.LABELS:
    agree = A[lab] == N[lab]
    cons[lab] = A[lab].where(agree, M[lab])
    for rid in A.index[~agree]:
        log.append({"REVIEW_ID": rid, "Label": lab, "Asma": A.at[rid, lab], "Nazanin": N.at[rid, lab],
                    "Moriah (adjudicator)": M.at[rid, lab], "Consensus": cons.at[rid, lab]})
bad = cons[~cons.isin(va.VALID).all(axis=1)]
if len(bad):
    sys.exit(f"Adjudicator label missing for: {', '.join(bad.index)}")

cons.reset_index().to_csv(VALIDATION / "completed" / "consensus_labels.csv", index=False)
va.OUT.mkdir(parents=True, exist_ok=True)
pd.DataFrame(log).to_csv(va.OUT / "adjudication_log.csv", index=False)
print(f"Consensus written: 200 reports, {len(log)} adjudicated labels out of {200 * len(va.LABELS)}")
print(pd.DataFrame(log).to_string(index=False))
