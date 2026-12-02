"""
Step 7: Draw the 200-report manual validation sample and build the blinded
reviewer package.

Sampling (approved validation plan, repository step 3): a simple random
sample of 100 silicone and 100 saline reports from the comparison set, drawn
with pandas DataFrame.sample and random_state = 600. To make the draw
independent of file order, reports are first sorted by numeric MDR_REPORT_KEY.
The sample is drawn from the full 2020 to 2025 comparison set, so it replaces
the 2024 to 2025 sample prepared for the midterm.

Ten additional practice reports (5 per group, random_state = 601) are drawn
from the remaining reports for reviewer calibration; they are not scored.

Blinding: reviewers see a study identifier (R001 to R200, assigned in a
random order with random_state = 600) and the narrative text only. The report
key, implant group, manufacturer, dates, codes and all automated labels are
held in a separate key file.

Outputs (manual_validation/)
  blinded_review_dataset.csv
  Reviewer_Worksheet_Asma.xlsx, Reviewer_Worksheet_Nazanin.xlsx
  automated_classification_key.csv        (do not share with reviewers)
  consensus_labels_TEMPLATE.csv
  sampling_record.json
"""

import hashlib
import json
import time

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

from config import PROCESSED, VALIDATION, LABEL, GROUPS, VALIDATION_SEED, VALIDATION_PER_GROUP

REVIEW_LABELS = ["RUPTURE", "DEFLATION", "LEAK", "CAPSULAR_CONTRACTURE", "INFECTION", "PAIN",
                 "OTHER_LOCAL_BIOLOGICAL", "SYSTEMIC_SYMPTOMS"]
METHODS = ["COMBINED", "CODE", "REASON", "REASON_EXPANDED", "EXTENDED", "DEVCODE", "ANYTEXT"]
REVIEWERS = ["Asma", "Nazanin"]

cls = pd.read_csv(PROCESSED / f"classified_dataset_{LABEL}.csv", dtype=str, keep_default_na=False)
cmp_ = cls[cls["IN_COMPARISON"] == "1"].copy()
cmp_["_k"] = cmp_["MDR_REPORT_KEY"].astype(int)
cmp_ = cmp_.sort_values("_k").reset_index(drop=True)

sample = pd.concat([cmp_[cmp_["IMPLANT_TYPE"] == g].sample(VALIDATION_PER_GROUP, random_state=VALIDATION_SEED)
                    for g in GROUPS])
rest = cmp_[~cmp_["MDR_REPORT_KEY"].isin(sample["MDR_REPORT_KEY"])]
practice = pd.concat([rest[rest["IMPLANT_TYPE"] == g].sample(5, random_state=VALIDATION_SEED + 1)
                      for g in GROUPS])

# Random presentation order so the two groups are interleaved.
sample = sample.sample(frac=1, random_state=VALIDATION_SEED).reset_index(drop=True)
sample["REVIEW_ID"] = [f"R{i:03d}" for i in range(1, len(sample) + 1)]
practice = practice.sample(frac=1, random_state=VALIDATION_SEED + 1).reset_index(drop=True)
practice["REVIEW_ID"] = [f"PRACTICE{i:02d}" for i in range(1, len(practice) + 1)]

narr = pd.read_csv(PROCESSED / f"narratives_by_report_{LABEL}.csv", dtype=str, keep_default_na=False)
narr = narr.set_index("MDR_REPORT_KEY")


def blind(df):
    out = pd.DataFrame({"REVIEW_ID": df["REVIEW_ID"]})
    out["EVENT_DESCRIPTION"] = df["MDR_REPORT_KEY"].map(narr["TEXT_TYPE_D"]).fillna("")
    out["MANUFACTURER_NARRATIVE"] = df["MDR_REPORT_KEY"].map(narr["TEXT_TYPE_N"]).fillna("")
    return out


blinded = blind(sample)
blinded.to_csv(VALIDATION / "blinded_review_dataset.csv", index=False)

# ---------------- Automated key (kept from reviewers) ----------------
key = sample[["REVIEW_ID", "MDR_REPORT_KEY", "IMPLANT_TYPE", "MFR_GROUP", "REPORT_YEAR",
              "REASON_TEXT", "REASON_STATEMENT", "REASON_INFORMATIVE", "REASON_UNCERTAIN",
              "PATIENT_PROBLEM_CODES", "DEVICE_PROBLEM_CODES", "PRIMARY_CATEGORY"]].copy()
for m in METHODS:
    for lab in REVIEW_LABELS + ["MECHANICAL", "BIOLOGICAL"]:
        col = f"{m}__{lab}"
        if col in sample and not (m == "CODE" and lab in ("DEFLATION", "LEAK")):
            key[f"AUTO__{m}__{lab}"] = sample[col]
key.to_csv(VALIDATION / "automated_classification_key.csv", index=False)

# ---------------- Consensus template ----------------
tmpl = pd.DataFrame({"REVIEW_ID": sample["REVIEW_ID"]})
for lab in REVIEW_LABELS:
    tmpl[lab] = ""
tmpl["RESOLUTION"] = ""            # "Agreed initially", "Resolved by discussion" or "Adjudicated"
tmpl["REASON_FOR_CHANGE"] = ""
tmpl.to_csv(VALIDATION / "consensus_labels_TEMPLATE.csv", index=False)

# ---------------- Reviewer worksheets ----------------
HEAD = Font(bold=True, color="FFFFFF")
FILL = PatternFill("solid", fgColor="1F3864")
WRAP = Alignment(wrap_text=True, vertical="top")


def sheet(ws, df, labels):
    cols = ["REVIEW_ID", "EVENT_DESCRIPTION", "MANUFACTURER_NARRATIVE"] + labels + ["NOTES"]
    ws.append(cols)
    for c in ws[1]:
        c.font, c.fill, c.alignment = HEAD, FILL, Alignment(wrap_text=True, vertical="center")
    for _, r in df.iterrows():
        ws.append([r["REVIEW_ID"], r["EVENT_DESCRIPTION"][:32000], r["MANUFACTURER_NARRATIVE"][:32000]]
                  + [""] * (len(labels) + 1))
    widths = {"A": 12, "B": 70, "C": 90}
    for col, w in widths.items():
        ws.column_dimensions[col].width = w
    for i in range(len(labels)):
        ws.column_dimensions[chr(ord("D") + i)].width = 14
    ws.column_dimensions[chr(ord("D") + len(labels))].width = 40
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = WRAP
    dv = DataValidation(type="list", formula1='"Yes,No,Unclear"', allow_blank=True,
                        showErrorMessage=True, errorTitle="Invalid value", error="Choose Yes, No or Unclear")
    ws.add_data_validation(dv)
    first, last = "D", chr(ord("D") + len(labels) - 1)
    dv.add(f"{first}2:{last}{len(df) + 1}")
    ws.freeze_panes = "B2"


for who in REVIEWERS:
    wb = Workbook()
    ws = wb.active
    ws.title = "Instructions"
    for line in [f"Reviewer: {who}",
                 "Read Reviewer_Guide_and_Classification_Definitions.md before starting.",
                 "1. Label the 10 rows on the Practice sheet first and discuss them with the other reviewer.",
                 "2. Then label all 200 rows on the Review sheet on your own. Do not discuss individual reports.",
                 "3. Enter Yes, No or Unclear in every label column (drop-down lists are provided).",
                 "4. Explain every Unclear label in NOTES.",
                 "5. Do not open automated_classification_key.csv and do not look up reports on the MAUDE website.",
                 "6. Return this file unchanged in name and structure."]:
        ws.append([line])
    ws.column_dimensions["A"].width = 110
    sheet(wb.create_sheet("Practice"), blind(practice), REVIEW_LABELS)
    sheet(wb.create_sheet("Review"), blinded, REVIEW_LABELS)
    wb.save(VALIDATION / f"Reviewer_Worksheet_{who}.xlsx")

practice_key = practice[["REVIEW_ID", "MDR_REPORT_KEY", "IMPLANT_TYPE"]]
practice_key.to_csv(VALIDATION / "practice_reports_key.csv", index=False)

record = {
    "created": time.strftime("%Y-%m-%d"),
    "source_dataset": f"data/processed/classified_dataset_{LABEL}.csv",
    "sampling_frame": "Comparison set (IN_COMPARISON = 1), reports received 2020 to 2025",
    "frame_size": {g: int((cmp_["IMPLANT_TYPE"] == g).sum()) for g in GROUPS},
    "frame_order": "sorted by numeric MDR_REPORT_KEY before sampling",
    "method": "pandas.DataFrame.sample(n=100, random_state=600) within each implant group",
    "pandas_version": pd.__version__, "numpy_version": np.__version__,
    "seed": VALIDATION_SEED, "per_group": VALIDATION_PER_GROUP,
    "presentation_order": "sample.sample(frac=1, random_state=600); REVIEW_ID R001 to R200 in that order",
    "practice_reports": "5 per group from the remaining reports, random_state=601",
    "sampled_report_keys_sha256": hashlib.sha256(
        ",".join(sorted(sample["MDR_REPORT_KEY"])).encode()).hexdigest(),
    "sample_composition": {
        "by_group": sample["IMPLANT_TYPE"].value_counts().to_dict(),
        "by_year": sample["REPORT_YEAR"].value_counts().sort_index().to_dict(),
        "by_manufacturer_group": sample["MFR_GROUP"].value_counts().to_dict(),
        "primary_category": sample["PRIMARY_CATEGORY"].value_counts().to_dict(),
    },
    "note": ("A simple random sample of 100 per group gives about +/-10 percentage points of "
             "precision for a proportion near 50% within each group. Rare labels (leak, infection, "
             "systemic symptoms) will have few positive reports and wide intervals."),
}
(VALIDATION / "sampling_record.json").write_text(json.dumps(record, indent=2))
print(json.dumps(record["sample_composition"], indent=2))
