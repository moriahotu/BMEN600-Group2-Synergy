"""
Step 2: Audit the extracted FDA tables and build the analysis-ready dataset.

Unit of analysis: one MAUDE report (MDR_REPORT_KEY). Follow-up (supplemental)
submissions share the key of the initial report, so they do not add rows.
One patient can still generate more than one report, for example one per
breast; this is examined in the sensitivity analyses (step 5).

Approved decisions carried forward from the midterm pipeline
(repository scripts 01 to 04, October 2026):
  * Implant group comes from the device product code: FTR only = Silicone,
    FWM only = Saline, both codes = "Both" (kept out of the comparison).
  * Study year is the year of the master record DATE_RECEIVED.
  * Each patient-problem code is counted once per report.
  * Codes 4580 to 4582 describe report completeness; they are tracked but
    are not clinical problems.
  * Comparison denominator: every report in a group with at least one
    patient-problem code.
  * Reports without patient or problem records are kept and flagged.

Outputs
  data/processed/analysis_dataset_2020-2025.csv     one row per report (all reports)
  data/processed/narratives_by_report_2020-2025.csv one text block per report
  quality_assurance/cleaning_log.csv                every check and decision with counts
  quality_assurance/audit_*.csv                     detailed audit tables
"""

import re

import numpy as np
import pandas as pd

from config import (RAW, PROCESSED, QA, YEARS, LABEL, PRODUCT_CODES, DEVICE_FILE,
                    MASTER_FILE, PATIENT_FILE, PROBLEM_FILE, DEVPROBLEM_FILE,
                    NARRATIVE_FILES, INFORMATION_STATUS_CODES)
from manufacturers import harmonize

log = []


def note(step, check, result, decision=""):
    log.append({"step": step, "check": check, "result": result, "decision": decision})
    print(f"[{step}] {check}: {result}" + (f" -> {decision}" if decision else ""))


def read(name):
    return pd.read_csv(RAW / name, dtype=str, keep_default_na=False, encoding="utf-8-sig")


def strip_all(df):
    for c in df.columns:
        df[c] = df[c].str.strip()
    return df


def indicators(df, code_col, prefix, keys):
    """Wide 0/1 table (uint8): one column per code, one row per report key."""
    codes = sorted(df[code_col].unique(), key=lambda c: (len(c), c))
    pos = {k: i for i, k in enumerate(keys)}
    cpos = {c: j for j, c in enumerate(codes)}
    mat = np.zeros((len(keys), len(codes)), dtype=np.uint8)
    mat[df["MDR_REPORT_KEY"].map(pos).values, df[code_col].map(cpos).values] = 1
    return pd.DataFrame(mat, columns=[f"{prefix}{c}" for c in codes], index=keys)


# =====================================================================
# 1. Device records
# =====================================================================
dev = strip_all(read(DEVICE_FILE))
note("device", "Device rows with product code FTR or FWM", f"{len(dev):,}")
note("device", "Unique report keys on those rows", f"{dev['MDR_REPORT_KEY'].nunique():,}")
note("device", "Exact duplicate device rows", f"{int(dev.duplicated().sum())}",
     "none removed" if not dev.duplicated().any() else "duplicates removed")
dev = dev.drop_duplicates()
dup_seq = int(dev.duplicated(["MDR_REPORT_KEY", "DEVICE_SEQUENCE_NO"]).sum())
note("device", "Repeated report key + device sequence number", f"{dup_seq}")
rows_per_key = dev.groupby("MDR_REPORT_KEY").size()
note("device", "Reports with more than one FTR/FWM device row",
     f"{int((rows_per_key > 1).sum()):,} (max {int(rows_per_key.max())} rows)",
     "device rows summarized to one row per report")
src_years = dev.groupby("MDR_REPORT_KEY")["SOURCE_FILE"].nunique()
note("device", "Reports appearing in more than one annual device file", f"{int((src_years > 1).sum())}")

dev["DEVICE_DATE_RECEIVED"] = pd.to_datetime(dev["DATE_RECEIVED"], format="%Y/%m/%d", errors="coerce")
note("device", "Device rows with an unparsable DATE_RECEIVED", f"{int(dev['DEVICE_DATE_RECEIVED'].isna().sum())}")
dev["MFR_GROUP_DEVICE"] = [harmonize(n, a) for n, a in
                           zip(dev["MANUFACTURER_D_NAME"], dev["MANUFACTURER_D_ADDRESS_1"])]


def year_or_nan(s):
    v = pd.to_numeric(s, errors="coerce")
    return v.where((v >= 1960) & (v <= 2026))


dev["IMPLANT_YEAR_NUM"] = year_or_nan(dev["IMPLANT_DATE_YEAR"])
dev["REMOVED_YEAR_NUM"] = year_or_nan(dev["DATE_REMOVED_YEAR"])
bad_years = int(((dev["IMPLANT_DATE_YEAR"] != "") & dev["IMPLANT_YEAR_NUM"].isna()).sum())
note("device", "Implant year present but outside 1960 to 2026 or not numeric", f"{bad_years}",
     "set to missing")
order = (dev["REMOVED_YEAR_NUM"] < dev["IMPLANT_YEAR_NUM"])
note("device", "Device rows with removal year before implant year", f"{int(order.sum())}",
     "duration set to missing for these rows")

# Consistency between the product code and the fill named in the brand or generic name.
# The product code remains the classification rule; conflicts are flagged for sensitivity analysis.
names = (dev["BRAND_NAME"] + " " + dev["GENERIC_NAME"]).str.upper()
says_saline = names.str.contains(r"SALINE|(?<!NON)(?<!NON-)INFLATABLE, INTERNAL|(?<!NON)(?<!NON-)INFLATABLE INTERNAL")
says_gel = names.str.contains(r"SILICONE GEL|GEL-FILLED|GEL FILLED|MEMORYGEL|MEMORYSHAPE|NON-?INFLATABLE|COHESIVE")
dev["NAME_FILL"] = np.select([says_gel & ~says_saline, says_saline & ~says_gel, says_gel & says_saline],
                             ["Gel", "Saline", "Both named"], "Not named")
dev["EXPANDER_BY_NAME"] = names.str.contains("EXPANDER").astype(int)
conflict = (((dev["DEVICE_REPORT_PRODUCT_CODE"] == "FTR") & (dev["NAME_FILL"] == "Saline"))
            | ((dev["DEVICE_REPORT_PRODUCT_CODE"] == "FWM") & (dev["NAME_FILL"] == "Gel")))
dev["FILL_NAME_CONFLICT"] = conflict.astype(int)
pd.crosstab(dev["NAME_FILL"], dev["DEVICE_REPORT_PRODUCT_CODE"]).to_csv(QA / "audit_product_code_vs_device_name.csv")
note("device", "Device rows whose name states the other fill type than the product code",
     f"{int(conflict.sum())}", "product code kept as the rule; reports flagged (FILL_NAME_CONFLICT)")
note("device", "Device rows named as tissue expanders", f"{int(dev['EXPANDER_BY_NAME'].sum())}",
     "kept; reports flagged (EXPANDER_BY_NAME)")

g = dev.groupby("MDR_REPORT_KEY")
codes = g["DEVICE_REPORT_PRODUCT_CODE"].agg(lambda s: "+".join(sorted(set(s))))
group_map = {"FTR": "Silicone", "FWM": "Saline", "FTR+FWM": "Both"}
devrep = pd.DataFrame({
    "IMPLANT_PRODUCT_CODES": codes,
    "IMPLANT_TYPE": codes.map(group_map),
    "DEVICE_ROW_COUNT": g.size(),
    "DEVICE_DATE_RECEIVED": g["DEVICE_DATE_RECEIVED"].min(),
    "DEVICE_SOURCE_FILE": g["SOURCE_FILE"].first(),
    "BRAND_NAME": g["BRAND_NAME"].agg(lambda s: " ; ".join(sorted(set(s) - {""}))),
    "MANUFACTURER_D_NAME": g["MANUFACTURER_D_NAME"].agg(lambda s: " ; ".join(sorted(set(s) - {""}))),
    "MFR_GROUP_DEVICE": g["MFR_GROUP_DEVICE"].agg(
        lambda s: s.iloc[0] if s.nunique() == 1 else "Multiple"),
    "IMPLANT_YEAR": g["IMPLANT_YEAR_NUM"].min(),
    "REMOVED_YEAR": g["REMOVED_YEAR_NUM"].max(),
    "DEVICE_RETURNED_TO_MFR": g["DEVICE_AVAILABILITY"].agg(lambda s: int((s == "R").any())),
    "DEVICE_EVALUATED_BY_MFR": g["DEVICE_EVALUATED_BY_MANUFACTUR"].agg(lambda s: int((s == "Y").any())),
    "UDI_DI_PRESENT": g["UDI-DI"].agg(lambda s: int((s != "").any())),
    "FILL_NAME_CONFLICT": g["FILL_NAME_CONFLICT"].max(),
    "EXPANDER_BY_NAME": g["EXPANDER_BY_NAME"].max(),
})
dur = devrep["REMOVED_YEAR"] - devrep["IMPLANT_YEAR"]
devrep["IMPLANT_DURATION_YEARS"] = dur.where(dur >= 0)
if devrep["IMPLANT_TYPE"].isna().any():
    raise ValueError("A report has an unexpected product-code combination.")
note("device", "Reports by implant group (device codes)",
     "; ".join(f"{k}={v:,}" for k, v in devrep["IMPLANT_TYPE"].value_counts().items()))

# =====================================================================
# 2. Master records
# =====================================================================
master = strip_all(read(MASTER_FILE))
note("master", "Master rows matched to breast implant report keys", f"{len(master):,}")
n_dup = int(master["MDR_REPORT_KEY"].duplicated().sum())
note("master", "Repeated report keys in the master extract", f"{n_dup}")
if n_dup:
    # Keep the most recently changed row so one row per report remains.
    master["_changed"] = pd.to_datetime(master["DATE_CHANGED"], format="%m/%d/%Y", errors="coerce")
    master = master.sort_values("_changed").drop_duplicates("MDR_REPORT_KEY", keep="last").drop(columns="_changed")
    note("master", "Repeated master keys resolved", f"{n_dup}", "kept the row with the latest DATE_CHANGED")
missing_master = sorted(set(devrep.index) - set(master["MDR_REPORT_KEY"]))
note("master", "Breast implant reports without a master record", f"{len(missing_master)}",
     "excluded (no receipt date)" if missing_master else "")

master["MASTER_DATE_RECEIVED"] = pd.to_datetime(master["DATE_RECEIVED"], format="%m/%d/%Y", errors="coerce")
note("master", "Master DATE_RECEIVED not parsable", f"{int(master['MASTER_DATE_RECEIVED'].isna().sum())}")
master["REPORT_YEAR"] = master["MASTER_DATE_RECEIVED"].dt.year.astype("Int64").astype(str)

keep_master = ["MDR_REPORT_KEY", "REPORT_NUMBER", "REPORT_SOURCE_CODE", "MASTER_DATE_RECEIVED",
               "REPORT_YEAR", "DATE_OF_EVENT", "DATE_REPORT", "ADVERSE_EVENT_FLAG",
               "PRODUCT_PROBLEM_FLAG", "EVENT_TYPE", "REPORTER_OCCUPATION_CODE",
               "HEALTH_PROFESSIONAL", "MANUFACTURER_G1_NAME", "MANUFACTURER_G1_STREET_1",
               "MANUFACTURER_G1_COUNTRY_CODE", "TYPE_OF_REPORT", "SOURCE_TYPE",
               "REPORTER_COUNTRY_CODE", "NUMBER_PATIENTS_IN_EVENT", "NUMBER_DEVICES_IN_EVENT",
               "SUMMARY_REPORT", "SUPPL_DATES_FDA_RECEIVED", "PMA_PMN_NUM"]
report = devrep.join(master[keep_master].set_index("MDR_REPORT_KEY"), how="inner")
report.index.name = "MDR_REPORT_KEY"
report = report.reset_index()

same_date = (report["MASTER_DATE_RECEIVED"] == report["DEVICE_DATE_RECEIVED"])
note("master", "Master and device DATE_RECEIVED agree", f"{int(same_date.sum()):,} of {len(report):,}")
yr_dev = report["DEVICE_SOURCE_FILE"].str.extract(r"(\d{4})")[0]
note("master", "Master receipt year equals the device file year",
     f"{int((yr_dev == report['REPORT_YEAR']).sum()):,} of {len(report):,}")
out_of_period = ~report["REPORT_YEAR"].isin(YEARS)
note("inclusion", "Reports with master receipt year outside 2020 to 2025", f"{int(out_of_period.sum())}",
     "excluded" if out_of_period.any() else "")
report = report[~out_of_period].copy()

report["MFR_GROUP"] = [harmonize(n, a) for n, a in
                       zip(report["MANUFACTURER_G1_NAME"], report["MANUFACTURER_G1_STREET_1"])]
blank_g1 = report["MANUFACTURER_G1_NAME"] == ""
note("master", "Reporting manufacturer (G1) name blank",
     f"{int(blank_g1.sum()):,} (by year: " + ", ".join(
         f"{y} {int((blank_g1 & report['REPORT_YEAR'].eq(y)).sum()):,}" for y in YEARS) + ")",
     "manufacturer group taken from the device record for these reports")
report["MFR_GROUP_SOURCE"] = np.where(blank_g1, "Device record", "Reporting manufacturer (G1)")
report.loc[blank_g1, "MFR_GROUP"] = report.loc[blank_g1, "MFR_GROUP_DEVICE"]
agree = (report["MFR_GROUP"] == report["MFR_GROUP_DEVICE"])
note("master", "Reporting-manufacturer group equals device-manufacturer group",
     f"{int(agree.sum()):,} of {len(report):,}")
report["SUPPLEMENT_COUNT"] = report["SUPPL_DATES_FDA_RECEIVED"].apply(
    lambda s: 0 if s == "" else len([x for x in s.split(",") if x.strip()]))

# =====================================================================
# 3. Patient records
# =====================================================================
pat = strip_all(read(PATIENT_FILE))
note("patient", "Patient rows for breast implant reports", f"{len(pat):,}")
pat = pat[pat["MDR_REPORT_KEY"].isin(report["MDR_REPORT_KEY"])]
dup_pat = int(pat.duplicated(["MDR_REPORT_KEY", "PATIENT_SEQUENCE_NUMBER"]).sum())
note("patient", "Repeated report key + patient sequence number", f"{dup_pat}")
pat = pat.drop_duplicates(["MDR_REPORT_KEY", "PATIENT_SEQUENCE_NUMBER"])
n_pat = pat.groupby("MDR_REPORT_KEY").size()
report["N_PATIENT_RECORDS"] = report["MDR_REPORT_KEY"].map(n_pat).fillna(0).astype(int)
note("patient", "Reports with more than one patient record", f"{int((n_pat > 1).sum())}")


def parse_age(text):
    m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*(YR|MO|WK|DA|DY|HR)", text.upper())
    if not m:
        return np.nan
    v, unit = float(m.group(1)), m.group(2)
    years = {"YR": v, "MO": v / 12, "WK": v / 52, "DA": v / 365, "DY": v / 365, "HR": v / 8760}[unit]
    return years if 0 < years <= 110 else np.nan


pat["AGE_YEARS"] = pat["PATIENT_AGE"].apply(parse_age)
na_age = pat["PATIENT_AGE"].str.upper().isin(["", "NA", "UNK", "UNKNOWN"])
note("patient", "Age blank, NA or unknown", f"{int(na_age.sum()):,}", "missing")
bad_age = int((~na_age & pat["AGE_YEARS"].isna()).sum())
note("patient", "Age given without a unit or outside 0 to 110 years", f"{bad_age}",
     "set to missing (unit cannot be assumed)")
first = pat.sort_values("PATIENT_SEQUENCE_NUMBER").drop_duplicates("MDR_REPORT_KEY")
report["PATIENT_AGE_YEARS"] = report["MDR_REPORT_KEY"].map(first.set_index("MDR_REPORT_KEY")["AGE_YEARS"])
report["PATIENT_SEX"] = report["MDR_REPORT_KEY"].map(first.set_index("MDR_REPORT_KEY")["PATIENT_SEX"]).fillna("")
report["PATIENT_SEX"] = report["PATIENT_SEX"].replace({"": "Not reported", "F": "Female", "M": "Male",
                                                       "U": "Unknown", "UNKNOWN": "Unknown",
                                                       "Female": "Female", "Male": "Male",
                                                       "Prefer Not To Disclose": "Not reported"})

# =====================================================================
# 4. Patient-problem codes
# =====================================================================
prob = strip_all(read(PROBLEM_FILE))
note("problem", "Patient-problem rows for breast implant reports", f"{len(prob):,}")
prob = prob[prob["MDR_REPORT_KEY"].isin(report["MDR_REPORT_KEY"]) & (prob["PROBLEM_CODE"] != "")]
before = len(prob)
prob = prob.drop_duplicates(["MDR_REPORT_KEY", "PROBLEM_CODE"])
note("problem", "Same code repeated within a report", f"{before - len(prob):,}", "counted once per report")
pdict = pd.read_csv(RAW / "patient_problem_code_dictionary.csv", dtype=str, keep_default_na=False)
pdict = pdict.rename(columns={"FDA_CODE": "PROBLEM_CODE", "TERM": "PROBLEM_DESCRIPTION"})
unmapped = sorted(set(prob["PROBLEM_CODE"]) - set(pdict["PROBLEM_CODE"]))
note("problem", "Problem codes absent from the FDA dictionary", f"{len(unmapped)}",
     ", ".join(unmapped) if unmapped else "")
ind = indicators(prob, "PROBLEM_CODE", "PROBLEM_", report["MDR_REPORT_KEY"].tolist())
pcols = list(ind.columns)
report = pd.concat([report.reset_index(drop=True), ind.reset_index(drop=True)], axis=1)
report["PATIENT_PROBLEM_CODES"] = report["MDR_REPORT_KEY"].map(
    prob.groupby("MDR_REPORT_KEY")["PROBLEM_CODE"].agg(lambda s: ";".join(sorted(s)))).fillna("")
report["N_PROBLEM_CODES"] = report[pcols].sum(axis=1)
clin = [c for c in pcols if c[8:] not in INFORMATION_STATUS_CODES]
report["N_CLINICAL_PROBLEM_CODES"] = report[clin].sum(axis=1)
report["HAS_PROBLEM_CODE"] = (report["N_PROBLEM_CODES"] > 0).astype(int)
used = pdict[pdict["PROBLEM_CODE"].isin([c[8:] for c in pcols])]
used.to_csv(PROCESSED / "patient_problem_codes_used.csv", index=False)

# =====================================================================
# 5. Device-problem codes
# =====================================================================
dprob = strip_all(read(DEVPROBLEM_FILE))
dprob = dprob[dprob["MDR_REPORT_KEY"].isin(report["MDR_REPORT_KEY"]) & (dprob["DEVICE_PROBLEM_CODE"] != "")]
before = len(dprob)
dprob = dprob.drop_duplicates(["MDR_REPORT_KEY", "DEVICE_PROBLEM_CODE"])
note("device problem", "Device-problem rows (unique per report)", f"{len(dprob):,}",
     f"{before - len(dprob):,} repeated codes counted once")
# Device-problem codes are stored as a list column (one indicator column per
# code would add several hundred mostly empty columns).
dlist = dprob.groupby("MDR_REPORT_KEY")["DEVICE_PROBLEM_CODE"].agg(lambda s: ";".join(sorted(s)))
report["DEVICE_PROBLEM_CODES"] = report["MDR_REPORT_KEY"].map(dlist).fillna("")
report["N_DEVICE_PROBLEM_CODES"] = report["MDR_REPORT_KEY"].map(dprob.groupby("MDR_REPORT_KEY").size()).fillna(0).astype(int)
dcols = [f"DEVPROB_{c}" for c in dprob["DEVICE_PROBLEM_CODE"].unique()]
ddict = pd.read_csv(RAW / "device_problem_code_dictionary.csv", dtype=str, keep_default_na=False)
ddict = ddict.rename(columns={"FDA_CODE": "DEVICE_PROBLEM_CODE", "TERM": "DEVICE_PROBLEM_DESCRIPTION"})
ddict[ddict["DEVICE_PROBLEM_CODE"].isin([c[8:] for c in dcols])].to_csv(
    PROCESSED / "device_problem_codes_used.csv", index=False)
unmapped_d = sorted(set(dprob["DEVICE_PROBLEM_CODE"]) - set(ddict["DEVICE_PROBLEM_CODE"]))
note("device problem", "Device-problem codes absent from the FDA dictionary", f"{len(unmapped_d)}",
     ", ".join(unmapped_d) if unmapped_d else "")

# =====================================================================
# 6. Narratives: one text block per report
# =====================================================================
parts = []
cols = ["MDR_REPORT_KEY", "MDR_TEXT_KEY", "TEXT_TYPE_CODE", "FOI_TEXT"]
keyset = set(report["MDR_REPORT_KEY"])
for f in NARRATIVE_FILES:
    t = pd.read_csv(RAW / f, dtype=str, keep_default_na=False, usecols=cols)
    t = strip_all(t)
    parts.append(t[t["MDR_REPORT_KEY"].isin(keyset)])
narr = pd.concat(parts, ignore_index=True)
del parts
note("narrative", "Narrative rows for included reports", f"{len(narr):,}")
before = len(narr)
narr = narr.drop_duplicates(["MDR_REPORT_KEY", "MDR_TEXT_KEY"])
note("narrative", "Repeated narrative text keys", f"{before - len(narr):,}", "kept once")
narr["_k"] = pd.to_numeric(narr["MDR_TEXT_KEY"], errors="coerce")
narr = narr.sort_values(["MDR_REPORT_KEY", "_k"])
text = narr.groupby("MDR_REPORT_KEY", sort=False)["FOI_TEXT"].agg(" ".join)
ntext = pd.DataFrame({"NARRATIVE": text})
for code in sorted(narr["TEXT_TYPE_CODE"].unique()):
    sub = narr[narr["TEXT_TYPE_CODE"] == code]
    ntext[f"TEXT_TYPE_{code}"] = sub.groupby("MDR_REPORT_KEY", sort=False)["FOI_TEXT"].agg(" ".join)
    ntext[f"TEXT_TYPE_{code}"] = ntext[f"TEXT_TYPE_{code}"].fillna("")
ntext.index.name = "MDR_REPORT_KEY"
ntext.reset_index().to_csv(PROCESSED / f"narratives_by_report_{LABEL}.csv", index=False)
report["NARRATIVE_PRESENT"] = report["MDR_REPORT_KEY"].map(text).fillna("").str.strip().ne("").astype(int)
report["NARRATIVE_CHARS"] = report["MDR_REPORT_KEY"].map(text).fillna("").str.len()
note("narrative", "Included reports with any narrative text",
     f"{int(report['NARRATIVE_PRESENT'].sum()):,} of {len(report):,}")
note("narrative", "Narrative text types present", ", ".join(
     f"{c}={int(narr['TEXT_TYPE_CODE'].eq(c).sum()):,}" for c in sorted(narr["TEXT_TYPE_CODE"].unique())))

# =====================================================================
# 7. Inclusion flags and summary
# =====================================================================
report["IN_COMPARISON"] = (report["IMPLANT_TYPE"].isin(["Silicone", "Saline"])
                           & report["HAS_PROBLEM_CODE"].eq(1)).astype(int)
for grp in ["Silicone", "Saline", "Both"]:
    m = report["IMPLANT_TYPE"].eq(grp)
    note("inclusion", f"{grp}: reports received 2020 to 2025", f"{int(m.sum()):,}")
both = int(report["IMPLANT_TYPE"].eq("Both").sum())
note("inclusion", "Reports listing both FTR and FWM", f"{both}", "excluded from the two-group comparison")
noprob = report["IMPLANT_TYPE"].isin(["Silicone", "Saline"]) & report["HAS_PROBLEM_CODE"].eq(0)
note("inclusion", "Single-group reports with no patient-problem code",
     f"{int(noprob.sum())} (Silicone {int((noprob & report['IMPLANT_TYPE'].eq('Silicone')).sum())}, "
     f"Saline {int((noprob & report['IMPLANT_TYPE'].eq('Saline')).sum())})",
     "excluded from the comparison denominator")
note("inclusion", "Reports in the two-group comparison",
     f"{int(report['IN_COMPARISON'].sum()):,} (Silicone "
     f"{int((report['IN_COMPARISON'].eq(1) & report['IMPLANT_TYPE'].eq('Silicone')).sum()):,}, Saline "
     f"{int((report['IN_COMPARISON'].eq(1) & report['IMPLANT_TYPE'].eq('Saline')).sum()):,})")
if report["MDR_REPORT_KEY"].duplicated().any():
    raise ValueError("Duplicate report rows after joining.")

report["MASTER_DATE_RECEIVED"] = report["MASTER_DATE_RECEIVED"].dt.strftime("%Y-%m-%d")
report["DEVICE_DATE_RECEIVED"] = report["DEVICE_DATE_RECEIVED"].dt.strftime("%Y-%m-%d")
report.to_csv(PROCESSED / f"analysis_dataset_{LABEL}.csv", index=False)
pd.DataFrame(log).to_csv(QA / "cleaning_log.csv", index=False)

# Missingness of descriptive fields among compared reports.
cmp_ = report[report["IN_COMPARISON"].eq(1)]
miss = []
for col, test in [("PATIENT_AGE_YEARS", cmp_["PATIENT_AGE_YEARS"].isna()),
                  ("PATIENT_SEX", cmp_["PATIENT_SEX"].isin(["Not reported", "Unknown"])),
                  ("DATE_OF_EVENT", cmp_["DATE_OF_EVENT"].eq("")),
                  ("IMPLANT_YEAR", cmp_["IMPLANT_YEAR"].isna()),
                  ("REMOVED_YEAR", cmp_["REMOVED_YEAR"].isna()),
                  ("IMPLANT_DURATION_YEARS", cmp_["IMPLANT_DURATION_YEARS"].isna()),
                  ("MANUFACTURER_G1_NAME", cmp_["MANUFACTURER_G1_NAME"].eq("")),
                  ("NARRATIVE", cmp_["NARRATIVE_PRESENT"].eq(0)),
                  ("DEVICE_PROBLEM_CODE", cmp_["N_DEVICE_PROBLEM_CODES"].eq(0))]:
    row = {"Field": col}
    for grp in ["Silicone", "Saline"]:
        m = cmp_["IMPLANT_TYPE"].eq(grp)
        row[f"{grp} missing n"] = int(test[m].sum())
        row[f"{grp} n"] = int(m.sum())
        row[f"{grp} missing %"] = round(100 * test[m].mean(), 1)
    miss.append(row)
pd.DataFrame(miss).to_csv(QA / "audit_missingness.csv", index=False)
print(pd.DataFrame(miss).to_string(index=False))
print(f"\nSaved data/processed/analysis_dataset_{LABEL}.csv ({len(report):,} reports)")
