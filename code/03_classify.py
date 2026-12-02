"""
Step 3: Classify every report into complication labels from several sources.

The approved method (midterm research plan, Section 4, and repository steps
3 and 4) is applied unchanged. Additional layers are calculated alongside it
for comparison and sensitivity analysis; they do not replace any approved label.

Label sources ("methods")
-------------------------
CODE      FDA patient-problem codes (mapping from repository step 4).
REASON    The narrative reason-for-reoperation statement, read with the
          approved regular expression (repository step 3). Approved categories:
          rupture, deflation, leak, capsular contracture.
COMBINED  The approved layered classification (repository step 4):
            rupture              = REASON rupture OR code 2208
            deflation, leak      = REASON only
            capsular contracture = code 1761 OR REASON contracture
            infection, pain, other local biological, systemic = CODE
          Mechanical = rupture OR deflation OR leak.
          Biological = capsular contracture, seroma, infection, granuloma,
          hematoma or breast pain.
          This is the PRIMARY classification used for the main comparison.

Secondary layers (not approved for the primary analysis; reported separately):
DEVCODE   FDA device-problem codes for mechanical failure (proposed mapping in
          results/tables/code_mapping_device_problem_codes.csv; needs team review).
ANYTEXT   A keyword anywhere in the narrative, including warning text. Used only
          to show how much a whole-text search overstates complications.
REASON_EXPANDED  The reason statement found with a broader pattern that also
          accepts "REASON FOR REOPERATION WAS/IS/DUE TO ..." without a colon.
EXTENDED  COMBINED plus REASON_EXPANDED labels for infection, pain and
          seroma/hematoma/granuloma (the Reading Week plan proposed adding
          infection and pain "where justified").

Each label is 0/1 at the report level, and several labels can apply to one report.

Review flags (no label is changed by a flag):
  REASON_UNINFORMATIVE   the statement exists but gives no reason
                         (for example "N/A", "THE PATIENT HAS NOT UNDERGONE EXPLANTATION")
  REASON_UNCERTAIN       a mechanical or contracture keyword in the reason
                         statement sits in the same statement as "suspected",
                         "possible" or a similar qualifier
  NARRATIVE_SIDE_OR_BILATERAL  approved context flag (repository step 3)

Output
  data/processed/classified_dataset_2020-2025.csv
  results/tables/code_mapping_patient_problem_codes.csv
  results/tables/code_mapping_device_problem_codes.csv
"""

import re

import numpy as np
import pandas as pd

from config import PROCESSED, TABLES, LABEL, RAW

LABELS = ["RUPTURE", "DEFLATION", "LEAK", "CAPSULAR_CONTRACTURE", "INFECTION", "PAIN",
          "OTHER_LOCAL_BIOLOGICAL", "SYSTEMIC_SYMPTOMS", "LYMPHOMA_OR_ALCL"]
MECH = ["RUPTURE", "DEFLATION", "LEAK"]
BIO = ["CAPSULAR_CONTRACTURE", "INFECTION", "PAIN", "OTHER_LOCAL_BIOLOGICAL"]

# ---------------- Patient-problem code mapping (repository step 4) ----------------
CODE_MAP = {
    "RUPTURE": ["2208"],
    "CAPSULAR_CONTRACTURE": ["1761"],
    "INFECTION": ["1930", "2446", "1735", "1768", "1690"],
    "PAIN": ["4504", "1994"],
    "OTHER_LOCAL_BIOLOGICAL": ["2069", "1876", "1884"],      # seroma, granuloma, hematoma
    "SYSTEMIC_SYMPTOMS": ["1849", "2355", "2551", "1958", "1877", "1880", "2033", "1732",
                          "2328", "2361", "2517"],
    "LYMPHOMA_OR_ALCL": ["3263", "4549"],
}
UNCLASSIFIED_NOTE = {"1924": "Failure of Implant: broad code, left unclassified (approved)",
                     "2360": "Deformity/Disfigurement: not assigned in the approved mapping"}

# ---------------- Device-problem code mapping (proposed, secondary) ----------------
DEVCODE_MAP = {
    "RUPTURE": ["1546", "1069", "4008", "2205", "1260", "1504", "1135", "1177"],
    "DEFLATION": ["1149", "4061"],
    "LEAK": ["1250", "1267", "1354"],
}

# ---------------- Reason-for-reoperation statement ----------------
REASON = re.compile(
    r"REASON FOR (?:DEVICE )?(?:EXPLANT AND/?\s?OR )?REOPERATION(?: IS)?\s*:\s*([^.]*)")
REASON_EXPANDED = re.compile(
    r"REASON FOR (?:DEVICE )?(?:EXPLANT(?:ATION)? AND/?\s?OR )?(?:REOPERATION|EXPLANT(?:ATION)?)"
    r"(?:\s+(?:IS|WAS|WERE|DUE TO)\s*:?|\s*:)\s*([^.]*)")
REASON_TERMS = {          # approved categories
    "RUPTURE": r"RUPTUR",
    "DEFLATION": r"DEFLAT",
    "LEAK": r"LEAK",
    "CAPSULAR_CONTRACTURE": r"CONTRACTUR|BAKER",
}
REASON_TERMS_EXTRA = {    # proposed extension, secondary only
    "INFECTION": r"INFECT|CELLULITIS|ABSCESS",
    "PAIN": r"\bPAIN",
    "OTHER_LOCAL_BIOLOGICAL": r"SEROMA|HEMATOMA|HAEMATOMA|GRANULOMA",
}
UNINFORMATIVE = re.compile(
    r"^\s*(N/?A|NA|UNK|UNKNOWN|NONE|NOT APPLICABLE|NOT PROVIDED|NOT REPORTED)\s*$|"
    r"HAS NOT UNDERGONE EXPLANTATION|NO INFORMATION REGARDING|NOT BEEN EXPLANTED|"
    r"NO EXPLANT|HAS NOT BEEN REOPERATED")
UNCERTAIN = re.compile(r"SUSPECT|POSSIBL|PROBABL|POTENTIAL|QUESTIONABLE|RULE(?:D)? OUT|"
                       r"UNCONFIRMED|NOT CONFIRMED|NO EVIDENCE|\bNO (?:RUPTUR|DEFLAT|LEAK|CAPSULAR)")

# ---------------- Whole-narrative keywords (comparison only) ----------------
ANYTEXT_TERMS = {
    "RUPTURE": r"RUPTUR",
    "DEFLATION": r"DEFLAT",
    "LEAK": r"LEAK|GEL BLEED",
    "CAPSULAR_CONTRACTURE": r"CONTRACTUR|BAKER",
    "INFECTION": r"INFECT|CELLULITIS|ABSCESS",
    "PAIN": r"\bPAIN",
    "OTHER_LOCAL_BIOLOGICAL": r"SEROMA|HEMATOMA|HAEMATOMA|GRANULOMA",
}
SIDE = (r"THIS RECORD IS FOR THE (?:LEFT|RIGHT)|ONE OF TWO|BILATERAL|BOTH BREASTS|"
        r"LEFT AND RIGHT|RIGHT AND LEFT")

# =====================================================================
report = pd.read_csv(PROCESSED / f"analysis_dataset_{LABEL}.csv", dtype=str, keep_default_na=False)
narr = pd.read_csv(PROCESSED / f"narratives_by_report_{LABEL}.csv", dtype=str, keep_default_na=False,
                   usecols=["MDR_REPORT_KEY", "NARRATIVE"])
text = report["MDR_REPORT_KEY"].map(narr.set_index("MDR_REPORT_KEY")["NARRATIVE"]).fillna("").str.upper()

out = report[[c for c in report.columns if not c.startswith("PROBLEM_")]].copy()
pcodes = report["PATIENT_PROBLEM_CODES"].str.split(";")
dcodes = report["DEVICE_PROBLEM_CODES"].str.split(";")


def has_any(code_lists, codes):
    s = set(codes)
    return code_lists.apply(lambda lst: int(bool(s.intersection(lst))))


# ---- CODE layer ----
for lab in LABELS:
    out[f"CODE__{lab}"] = has_any(pcodes, CODE_MAP[lab]) if lab in CODE_MAP else 0
out["CODE__FAILURE_OF_IMPLANT"] = has_any(pcodes, ["1924"])
out["CODE__DEFORMITY"] = has_any(pcodes, ["2360"])

# ---- DEVCODE layer ----
for lab in MECH:
    out[f"DEVCODE__{lab}"] = has_any(dcodes, DEVCODE_MAP[lab])

# ---- REASON layer (approved pattern) ----
reason = text.apply(lambda t: " | ".join(REASON.findall(t)))
out["REASON_TEXT"] = reason
out["REASON_STATEMENT"] = reason.str.strip().ne("").astype(int)
statements = reason.apply(lambda s: [x.strip() for x in s.split(" | ") if x.strip()])
# Template sentences that some manufacturers append after the reason are removed
# before judging whether the statement gives a reason.
BOILERPLATE = re.compile(r"MENTOR IS SUBMITTING THIS REPORT.*$|MANUFACTURER.S REFERENCE NUMBER.*$|"
                         r"SINCE THE DEVICE HAS NOT BEEN RETURNED.*$")
core = statements.apply(lambda lst: [BOILERPLATE.sub("", x).strip(" ,;:") for x in lst])
informative = core.apply(lambda lst: [x for x in lst if x and not UNINFORMATIVE.search(x)])
out["REASON_INFORMATIVE"] = informative.apply(lambda lst: int(len(lst) > 0))
out["REASON_UNINFORMATIVE"] = (out["REASON_STATEMENT"].eq(1) & out["REASON_INFORMATIVE"].eq(0)).astype(int)
for lab, pat in REASON_TERMS.items():
    out[f"REASON__{lab}"] = reason.str.contains(pat, regex=True).astype(int)
kw = re.compile("|".join(REASON_TERMS.values()))
out["REASON_UNCERTAIN"] = statements.apply(
    lambda lst: int(any(kw.search(x) and UNCERTAIN.search(x) for x in lst)))

# ---- REASON_EXPANDED layer ----
reason_x = text.apply(lambda t: " | ".join(REASON_EXPANDED.findall(t)))
out["REASON_EXPANDED_TEXT"] = reason_x
out["REASON_EXPANDED_STATEMENT"] = reason_x.str.strip().ne("").astype(int)
for lab, pat in {**REASON_TERMS, **REASON_TERMS_EXTRA}.items():
    out[f"REASON_EXPANDED__{lab}"] = reason_x.str.contains(pat, regex=True).astype(int)

# ---- ANYTEXT layer ----
for lab, pat in ANYTEXT_TERMS.items():
    out[f"ANYTEXT__{lab}"] = text.str.contains(pat, regex=True).astype(int)
out["NARRATIVE_SIDE_OR_BILATERAL"] = text.str.contains(SIDE, regex=True).astype(int)
out["NARRATIVE_MAMMOGRAM"] = text.str.contains("MAMMOGR").astype(int)

# ---- COMBINED (approved, primary) ----
out["COMBINED__RUPTURE"] = out["REASON__RUPTURE"] | out["CODE__RUPTURE"]
out["COMBINED__DEFLATION"] = out["REASON__DEFLATION"]
out["COMBINED__LEAK"] = out["REASON__LEAK"]
out["COMBINED__CAPSULAR_CONTRACTURE"] = out["REASON__CAPSULAR_CONTRACTURE"] | out["CODE__CAPSULAR_CONTRACTURE"]
for lab in ["INFECTION", "PAIN", "OTHER_LOCAL_BIOLOGICAL", "SYSTEMIC_SYMPTOMS", "LYMPHOMA_OR_ALCL"]:
    out[f"COMBINED__{lab}"] = out[f"CODE__{lab}"]

# ---- EXTENDED (secondary) ----
for lab in LABELS:
    col = out[f"COMBINED__{lab}"]
    if f"REASON_EXPANDED__{lab}" in out:
        col = col | out[f"REASON_EXPANDED__{lab}"]
    out[f"EXTENDED__{lab}"] = col

# ---- Summary categories for every method ----
for m in ["CODE", "REASON", "REASON_EXPANDED", "COMBINED", "EXTENDED", "DEVCODE", "ANYTEXT"]:
    mech = [f"{m}__{l}" for l in MECH if f"{m}__{l}" in out]
    bio = [f"{m}__{l}" for l in BIO if f"{m}__{l}" in out]
    out[f"{m}__MECHANICAL"] = out[mech].max(axis=1) if mech else 0
    if bio:
        out[f"{m}__BIOLOGICAL"] = out[bio].max(axis=1)

# Primary mutually exclusive category (approved table 7 logic plus visible "unclear").
mech, bio = out["COMBINED__MECHANICAL"].eq(1), out["COMBINED__BIOLOGICAL"].eq(1)
out["PRIMARY_CATEGORY"] = np.select(
    [mech & bio, mech, bio,
     out["REASON_INFORMATIVE"].eq(1) | out["N_CLINICAL_PROBLEM_CODES"].astype(int).gt(0)],
    ["Mechanical and biological", "Mechanical only", "Biological only",
     "Neither (other reported problem)"],
    default="Not classifiable (no informative reason or clinical code)")
out["N_COMBINED_LABELS"] = out[[f"COMBINED__{l}" for l in LABELS]].sum(axis=1)

out.to_csv(PROCESSED / f"classified_dataset_{LABEL}.csv", index=False)

# ---- Code mapping tables for review ----
pd_used = pd.read_csv(PROCESSED / "patient_problem_codes_used.csv", dtype=str, keep_default_na=False)
inv = {c: lab for lab, cs in CODE_MAP.items() for c in cs}
cmp_ = report["IN_COMPARISON"] == "1"
pc_counts = pcodes[cmp_].explode().value_counts()
rows = []
for _, r in pd_used.iterrows():
    c = r["PROBLEM_CODE"]
    lab = inv.get(c, "")
    cat = ("Mechanical" if lab in MECH else "Biological" if lab in BIO else
           "Systemic" if lab == "SYSTEMIC_SYMPTOMS" else "Cancer" if lab == "LYMPHOMA_OR_ALCL" else
           "Report completeness" if c in {"4580", "4581", "4582"} else "Unclassified")
    rows.append({"Code": c, "Term": r["PROBLEM_DESCRIPTION"], "Reports in comparison": int(pc_counts.get(c, 0)),
                 "Label in approved mapping": lab, "Category": cat,
                 "Note": UNCLASSIFIED_NOTE.get(c, ""),
                 "Reviewer A category": "", "Reviewer B category": "", "Agreed category": ""})
pd.DataFrame(rows).sort_values("Reports in comparison", ascending=False).to_csv(
    TABLES / "code_mapping_patient_problem_codes.csv", index=False)

ddict = pd.read_csv(RAW / "device_problem_code_dictionary.csv", dtype=str, keep_default_na=False)
dinv = {c: lab for lab, cs in DEVCODE_MAP.items() for c in cs}
dc_counts = dcodes[cmp_].explode().value_counts()
rows = [{"Code": c, "Term": ddict.set_index("FDA_CODE")["TERM"].get(c, "(not in FDA dictionary)"),
         "Reports in comparison": int(n), "Proposed label": dinv.get(c, ""),
         "Proposed category": "Mechanical" if c in dinv else "Not mapped",
         "Reviewer A category": "", "Reviewer B category": "", "Agreed category": ""}
        for c, n in dc_counts.items() if c]
pd.DataFrame(rows).to_csv(TABLES / "code_mapping_device_problem_codes.csv", index=False)

c = out[cmp_]
print(pd.crosstab(c["PRIMARY_CATEGORY"], c["IMPLANT_TYPE"]))
for m in ["CODE", "REASON", "COMBINED", "EXTENDED", "DEVCODE", "ANYTEXT"]:
    print(m, c.groupby("IMPLANT_TYPE")[[f"{m}__MECHANICAL"] + ([f"{m}__BIOLOGICAL"] if f"{m}__BIOLOGICAL" in c else [])].mean().round(3).to_dict())
print("Reason statement:", c.groupby("IMPLANT_TYPE")["REASON_STATEMENT"].mean().round(3).to_dict(),
      "informative:", c.groupby("IMPLANT_TYPE")["REASON_INFORMATIVE"].mean().round(3).to_dict(),
      "uncertain:", c.groupby("IMPLANT_TYPE")["REASON_UNCERTAIN"].sum().to_dict())
