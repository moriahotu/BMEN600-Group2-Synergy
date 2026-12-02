"""
Step 9: Data dictionary for the analysis-ready and classified datasets.

For every column: source, meaning, format, and the share of blank values in
the comparison set. Indicator families (PROBLEM_<code>, <METHOD>__<LABEL>)
are described once per family, with the column count.

Output: data/processed/DATA_DICTIONARY.csv
"""

import re

import pandas as pd

from config import PROCESSED, LABEL

FDA = "FDA MAUDE"
D = {
    "MDR_REPORT_KEY": (FDA + " (all tables)", "Unique FDA identifier of a report; unit of analysis", "Integer stored as text"),
    "IMPLANT_PRODUCT_CODES": ("Derived from device table", "FDA product codes on the report's device records: FTR, FWM or FTR+FWM", "Text"),
    "IMPLANT_TYPE": ("Derived from device table", "Silicone (FTR only), Saline (FWM only) or Both", "Category"),
    "DEVICE_ROW_COUNT": ("Derived from device table", "Number of FTR/FWM device records on the report", "Integer"),
    "DEVICE_DATE_RECEIVED": (FDA + " device table", "Date FDA received the report (device record)", "YYYY-MM-DD"),
    "DEVICE_SOURCE_FILE": ("Extraction", "Annual FDA device file containing the record", "Text"),
    "BRAND_NAME": (FDA + " device table", "Brand name(s) as reported; several separated by ' ; '", "Free text"),
    "MANUFACTURER_D_NAME": (FDA + " device table", "Device manufacturer name(s) as reported", "Free text"),
    "MFR_GROUP_DEVICE": ("Derived (code/manufacturers.py)", "Harmonized manufacturer group from the device record; 'Multiple' if records disagree", "Category"),
    "IMPLANT_YEAR": (FDA + " device table", "Year of implantation (earliest across device records); values outside 1960 to 2026 set missing", "Year"),
    "REMOVED_YEAR": (FDA + " device table", "Year of removal (latest across device records)", "Year"),
    "DEVICE_RETURNED_TO_MFR": (FDA + " device table", "1 if DEVICE_AVAILABILITY = R (returned to manufacturer) on any record", "0/1"),
    "DEVICE_EVALUATED_BY_MFR": (FDA + " device table", "1 if DEVICE_EVALUATED_BY_MANUFACTUR = Y on any record", "0/1"),
    "UDI_DI_PRESENT": (FDA + " device table", "1 if a UDI device identifier is recorded", "0/1"),
    "FILL_NAME_CONFLICT": ("Derived (audit)", "1 if a device name states the other fill type than the product code", "0/1"),
    "EXPANDER_BY_NAME": ("Derived (audit)", "1 if a device name describes a tissue expander", "0/1"),
    "IMPLANT_DURATION_YEARS": ("Derived", "REMOVED_YEAR minus IMPLANT_YEAR; missing if either is missing or negative", "Years"),
    "REPORT_NUMBER": (FDA + " master table", "Manufacturer or FDA report number", "Text"),
    "REPORT_SOURCE_CODE": (FDA + " master table", "M = manufacturer, P = voluntary, U = user facility", "Code"),
    "MASTER_DATE_RECEIVED": (FDA + " master table", "Date FDA received the report; defines the study year", "YYYY-MM-DD"),
    "REPORT_YEAR": ("Derived", "Year of MASTER_DATE_RECEIVED (2020 to 2025)", "Year"),
    "DATE_OF_EVENT": (FDA + " master table", "Date of the adverse event as reported", "MM/DD/YYYY text"),
    "DATE_REPORT": (FDA + " master table", "Date of the report", "MM/DD/YYYY text"),
    "ADVERSE_EVENT_FLAG": (FDA + " master table", "Y if the report describes an adverse event", "Y/N"),
    "PRODUCT_PROBLEM_FLAG": (FDA + " master table", "Y if the report describes a product problem", "Y/N"),
    "EVENT_TYPE": (FDA + " master table", "IN = injury, M = malfunction, D = death, O = other", "Code"),
    "REPORTER_OCCUPATION_CODE": (FDA + " master table", "Reporter occupation code", "Code"),
    "HEALTH_PROFESSIONAL": (FDA + " master table", "Y if reported by a health professional", "Y/N"),
    "MANUFACTURER_G1_NAME": (FDA + " master table", "Name of the reporting manufacturer (blank for most 2020 and 2021 reports)", "Free text"),
    "MANUFACTURER_G1_STREET_1": (FDA + " master table", "Address of the reporting manufacturer", "Free text"),
    "MANUFACTURER_G1_COUNTRY_CODE": (FDA + " master table", "Country of the reporting manufacturer", "Code"),
    "TYPE_OF_REPORT": (FDA + " master table", "Initial or follow-up report types submitted", "Code list"),
    "SOURCE_TYPE": (FDA + " master table", "Sources of the manufacturer's information", "Code list"),
    "REPORTER_COUNTRY_CODE": (FDA + " master table", "Country of the reporter", "Code"),
    "NUMBER_PATIENTS_IN_EVENT": (FDA + " master table", "Number of patients in the event", "Integer text"),
    "NUMBER_DEVICES_IN_EVENT": (FDA + " master table", "Number of devices in the event", "Integer text"),
    "SUMMARY_REPORT": (FDA + " master table", "Summary report flag", "Y/N"),
    "SUPPL_DATES_FDA_RECEIVED": (FDA + " master table", "Dates FDA received supplemental reports", "Comma-separated dates"),
    "PMA_PMN_NUM": (FDA + " master table", "Premarket approval or notification number", "Text"),
    "MFR_GROUP": ("Derived (code/manufacturers.py)", "Harmonized manufacturer group: reporting manufacturer (G1) when recorded, otherwise the device record", "Category"),
    "MFR_GROUP_SOURCE": ("Derived", "Field used for MFR_GROUP", "Category"),
    "SUPPLEMENT_COUNT": ("Derived", "Number of supplemental report dates", "Integer"),
    "N_PATIENT_RECORDS": (FDA + " patient table", "Number of patient records linked to the report", "Integer"),
    "PATIENT_AGE_YEARS": (FDA + " patient table", "Age in years from PATIENT_AGE (unit required); first patient record", "Number"),
    "PATIENT_SEX": (FDA + " patient table", "Female, Male, Unknown or Not reported", "Category"),
    "PATIENT_PROBLEM_CODES": (FDA + " patient-problem table", "All patient-problem codes on the report, each once", "Semicolon list"),
    "N_PROBLEM_CODES": ("Derived", "Number of distinct patient-problem codes", "Integer"),
    "N_CLINICAL_PROBLEM_CODES": ("Derived", "Number of distinct codes excluding 4580 to 4582 (report completeness)", "Integer"),
    "HAS_PROBLEM_CODE": ("Derived", "1 if the report has at least one patient-problem code", "0/1"),
    "DEVICE_PROBLEM_CODES": (FDA + " device-problem table", "All device-problem codes on the report, each once", "Semicolon list"),
    "N_DEVICE_PROBLEM_CODES": ("Derived", "Number of distinct device-problem codes", "Integer"),
    "NARRATIVE_PRESENT": (FDA + " narrative table", "1 if any narrative text exists", "0/1"),
    "NARRATIVE_CHARS": ("Derived", "Length of the combined narrative", "Integer"),
    "IN_COMPARISON": ("Derived", "1 if Silicone or Saline and at least one patient-problem code (comparison denominator)", "0/1"),
    "REASON_TEXT": ("Derived (03_classify.py)", "Text captured by the approved reason-for-reoperation pattern; several statements separated by ' | '", "Text"),
    "REASON_STATEMENT": ("Derived", "1 if the approved pattern found a statement", "0/1"),
    "REASON_INFORMATIVE": ("Derived", "1 if at least one statement gives a reason (not 'N/A', 'not undergone explantation', etc.)", "0/1"),
    "REASON_UNINFORMATIVE": ("Derived", "1 if a statement exists but none gives a reason", "0/1"),
    "REASON_UNCERTAIN": ("Derived (review flag)", "1 if a complication keyword shares a statement with 'suspected', 'possible' or similar", "0/1"),
    "REASON_EXPANDED_TEXT": ("Derived (secondary)", "Text captured by the expanded pattern (also 'WAS', 'IS', 'DUE TO' without a colon)", "Text"),
    "REASON_EXPANDED_STATEMENT": ("Derived (secondary)", "1 if the expanded pattern found a statement", "0/1"),
    "NARRATIVE_SIDE_OR_BILATERAL": ("Derived (approved context flag)", "1 if the narrative refers to one side or a bilateral case", "0/1"),
    "NARRATIVE_MAMMOGRAM": ("Derived (context flag)", "1 if the narrative mentions mammography", "0/1"),
    "PRIMARY_CATEGORY": ("Derived", "Mutually exclusive primary category from the COMBINED labels", "Category"),
    "N_COMBINED_LABELS": ("Derived", "Number of COMBINED labels on the report", "Integer"),
}
FAMILIES = [
    (r"^PROBLEM_\d+$", "Derived from patient-problem table", "1 if the report lists this patient-problem code (code in the column name)", "0/1"),
    (r"^CODE__", "Derived (patient-problem codes)", "Label from the approved patient-problem code mapping", "0/1"),
    (r"^REASON__", "Derived (approved reason statement)", "Label from the approved reason-for-reoperation pattern", "0/1"),
    (r"^REASON_EXPANDED__", "Derived (secondary)", "Label from the expanded reason pattern", "0/1"),
    (r"^DEVCODE__", "Derived (secondary)", "Label from the proposed device-problem code mapping", "0/1"),
    (r"^ANYTEXT__", "Derived (comparison only)", "Keyword anywhere in the narrative, including warning text", "0/1"),
    (r"^COMBINED__", "Derived (approved primary classification)", "Primary layered label: codes plus reason statement", "0/1"),
    (r"^EXTENDED__", "Derived (secondary)", "COMBINED plus expanded reason-text labels", "0/1"),
]

cls = pd.read_csv(PROCESSED / f"classified_dataset_{LABEL}.csv", dtype=str, keep_default_na=False)
base = pd.read_csv(PROCESSED / f"analysis_dataset_{LABEL}.csv", dtype=str, keep_default_na=False, nrows=5)
cmp_ = cls[cls["IN_COMPARISON"] == "1"]
rows, seen = [], set()
for col in list(base.columns) + [c for c in cls.columns if c not in base.columns]:
    fam = next((f for f in FAMILIES if re.match(f[0], col)), None)
    if fam and not col.startswith(("CODE__", "REASON__", "REASON_EXPANDED__", "DEVCODE__", "ANYTEXT__",
                                   "COMBINED__", "EXTENDED__")):
        if fam[0] in seen:
            continue
        seen.add(fam[0])
        n = sum(bool(re.match(fam[0], c)) for c in base.columns)
        rows.append({"Column": "PROBLEM_<code>", "Dataset": "analysis", "Source": fam[1],
                     "Description": f"{fam[2]} ({n} columns; codes in data/processed/patient_problem_codes_used.csv)",
                     "Format": fam[3], "Blank in comparison set (%)": ""})
        continue
    src, desc, fmt = D.get(col, (fam[1], f"{fam[2]}: {col.split('__')[-1].replace('_', ' ').lower()}", fam[3]) if fam
                       else ("", "", ""))
    blank = round(100 * (cmp_[col] == "").mean(), 1) if col in cmp_ else ""
    rows.append({"Column": col, "Dataset": "analysis and classified" if col in base.columns else "classified",
                 "Source": src, "Description": desc, "Format": fmt, "Blank in comparison set (%)": blank})
dd = pd.DataFrame(rows)
missing = dd[dd["Description"] == ""]["Column"].tolist()
dd.to_csv(PROCESSED / "DATA_DICTIONARY.csv", index=False)
print(f"{len(dd)} entries written; undocumented columns: {missing}")
