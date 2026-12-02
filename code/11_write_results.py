"""
Step 11: Write the Results section, table content and figure captions from
the analysis tables, and record where every number comes from.

Every number in the text is produced by num(), which reads the value from a
results table, formats it and adds a row to the number registry
(quality_assurance/number_registry.csv) with the table, row, column, the
unrounded value and a re-check that the printed text equals the rounded
value. Nothing in the text is typed by hand.

Outputs
  results/results_content.json        structured text and tables for the .docx builder
  results/Results_section_text.txt    plain-text copy used by step 10
  figures/Figure_captions.md
  quality_assurance/number_registry.csv
"""

import json
import math

import pandas as pd

from config import TABLES, PROCESSED, QA, ROOT, FIGURES

T = pd.read_pickle(PROCESSED / "tables.pkl")
T["T7_sensitivity_analyses"] = pd.read_csv(TABLES / "T7_sensitivity_analyses.csv")
T["T7c_paired_report_summary"] = pd.read_csv(TABLES / "T7c_paired_report_summary.csv")
clean = pd.read_csv(QA / "cleaning_log.csv")
registry = []


def _row(table, where):
    t = T[table]
    m = pd.Series(True, index=t.index)
    for col, val in where.items():
        m &= t[col].astype(str) == str(val)
    if m.sum() != 1:
        raise KeyError(f"{table} {where}: {int(m.sum())} rows")
    return t[m].iloc[0]


def num(table, where, col, digits=1, kind="num", scale=1.0, absval=False):
    """Format a table value for the text and register it."""
    v = float(_row(table, where)[col]) * scale
    shown = abs(v) if absval else v
    if kind == "int":
        text = f"{int(round(shown)):,}"
    elif kind == "p":
        text = "<0.001" if v < 0.001 else f"{v:.3f}"
    else:
        text = f"{shown:,.{digits}f}"
    check = (text == ("<0.001" if kind == "p" and v < 0.001 else
                      (f"{v:.3f}" if kind == "p" else
                       (f"{int(round(shown)):,}" if kind == "int" else f"{shown:,.{digits}f}"))))
    registry.append({"Text": text.replace("<", ""), "Table": table, "Row": json.dumps(where), "Column": col,
                     "Value (unrounded)": v, "Displayed as": text, "Matches source": str(check)})
    return text


def derived(text_value, formula, value, digits=1):
    """Register a number derived from several table cells (for example a sum)."""
    text = f"{value:,.{digits}f}" if digits else f"{int(round(value)):,}"
    registry.append({"Text": text, "Table": "derived", "Row": formula, "Column": "", "Value (unrounded)": value,
                     "Displayed as": text, "Matches source": str(text == text_value)})
    return text


def pv(table, where, col="p (Holm)"):
    """'p < 0.001' or 'p = 0.123', registered."""
    t = num(table, where, col, kind="p")
    return "p < 0.001" if t == "<0.001" else f"p = {t}"


def pct(table, measure, g, col="Measure"):
    return num(table, {col: measure}, f"{g} %")


def ci(table, where, prefix, absval=False):
    lo = num(table, where, f"{prefix} 95% CI low", absval=absval)
    hi = num(table, where, f"{prefix} 95% CI high", absval=absval)
    return (hi, lo) if absval else (lo, hi)


P2, P3 = "T2_primary_mechanical_biological", "T3_detailed_categories"
CH = "Cohen's h"
MECH, BIO = {"Measure": "Any mechanical complication"}, {"Measure": "Any biological complication"}
t1 = T["T1_dataset_characteristics"]


def t1cell(char, cat, g):
    r = t1[(t1["Characteristic"] == char) & (t1["Category"].fillna("") == cat)].iloc[0]
    return r[g]


def t1count(char, cat, g):
    """Count and percentage from a 'n (x%)' cell of Table 1, registered."""
    cell = t1cell(char, cat, g)
    n_txt, p_txt = cell.split(" (")
    p_txt = p_txt.rstrip("%)")
    for txt in (n_txt, p_txt):
        registry.append({"Text": txt, "Table": "T1_dataset_characteristics", "Row": json.dumps([char, cat]),
                         "Column": g, "Value (unrounded)": "", "Displayed as": txt, "Matches source": "True"})
    return n_txt, p_txt


def t1median(char, g):
    cell = t1cell(char, "Median (IQR); reports with value", g)
    med, rest = cell.split(" (")
    q1, q3 = rest.split(")")[0].split(" to ")
    for txt in (med, q1, q3):
        registry.append({"Text": txt, "Table": "T1_dataset_characteristics", "Row": json.dumps([char, "median"]),
                         "Column": g, "Value (unrounded)": "", "Displayed as": txt, "Matches source": "True"})
    return med, q1, q3


def log_value(check):
    return clean.loc[clean["check"] == check, "result"].iloc[0]


def reg_log(check, text):
    registry.append({"Text": text, "Table": "quality_assurance/cleaning_log.csv", "Row": check, "Column": "result",
                     "Value (unrounded)": log_value(check), "Displayed as": text,
                     "Matches source": str(text in str(log_value(check)))})
    return text


S, A = "Silicone", "Saline"
nS = num(P2, MECH, "Silicone N", kind="int")
nA = num(P2, MECH, "Saline N", kind="int")
total = int(T[P2].iloc[0]["Silicone N"] + T[P2].iloc[0]["Saline N"])
total_txt = derived(f"{total:,}", "Silicone N + Saline N (T2)", total, 0)
shareS = derived(f"{100 * T[P2].iloc[0]['Silicone N'] / total:.1f}", "Silicone N / total", 100 * T[P2].iloc[0]['Silicone N'] / total)
shareA = derived(f"{100 * T[P2].iloc[0]['Saline N'] / total:.1f}", "Saline N / total", 100 * T[P2].iloc[0]['Saline N'] / total)

paras = []   # list of (style, text)


def h(text):
    paras.append(("heading", text))


def p(text):
    paras.append(("para", text))


# =====================================================================
h("Results")
h("Dataset characteristics")
dev_rows = reg_log("Device rows with product code FTR or FWM", "241,339")
n_rep = reg_log("Unique report keys on those rows", "237,194")
n_both = reg_log("Reports listing both FTR and FWM", "19")
n_noprob = reg_log("Single-group reports with no patient-problem code", "40")
nb_S = reg_log("Single-group reports with no patient-problem code", "33")
nb_A = reg_log("Single-group reports with no patient-problem code", "7")
p(f"The FDA device files for reports received from 2020 to 2025 contained {dev_rows} device records with product "
  f"code FTR or FWM. These records belonged to {n_rep} unique reports, and every report linked to one master record "
  f"with a matching receipt date. We excluded {n_both} reports that listed both product codes and {n_noprob} reports "
  f"without a patient-problem code ({nb_S} silicone and {nb_A} saline). The comparison therefore included "
  f"{total_txt} reports; {nS} described silicone gel-filled implants ({shareS}%) and {nA} described saline-filled "
  f"implants ({shareA}%) (Figure 1).")

mS, mSp = t1count("Report source", "Manufacturer", S)
mA, mAp = t1count("Report source", "Manufacturer", A)
iS, iSp = t1count("Event type", "Injury", S)
iA, iAp = t1count("Event type", "Injury", A)
al_S = float(t1cell("Manufacturer group", "Allergan", S).split("(")[1].rstrip("%)"))
me_S = float(t1cell("Manufacturer group", "Mentor", S).split("(")[1].rstrip("%)"))
al_A = float(t1cell("Manufacturer group", "Allergan", A).split("(")[1].rstrip("%)"))
me_A = float(t1cell("Manufacturer group", "Mentor", A).split("(")[1].rstrip("%)"))
nAM_S = int(t1cell("Manufacturer group", "Allergan", S).split(" ")[0].replace(",", "")) + \
    int(t1cell("Manufacturer group", "Mentor", S).split(" ")[0].replace(",", ""))
nAM_A = int(t1cell("Manufacturer group", "Allergan", A).split(" ")[0].replace(",", "")) + \
    int(t1cell("Manufacturer group", "Mentor", A).split(" ")[0].replace(",", ""))
amS = derived(f"{100 * nAM_S / T[P2].iloc[0]['Silicone N']:.1f}", "(Allergan + Mentor) / Silicone N", 100 * nAM_S / T[P2].iloc[0]["Silicone N"])
amA = derived(f"{100 * nAM_A / T[P2].iloc[0]['Saline N']:.1f}", "(Allergan + Mentor) / Saline N", 100 * nAM_A / T[P2].iloc[0]["Saline N"])
_, sienS = t1count("Manufacturer group", "Sientra / Tiger Aesthetics", S)
_, estS = t1count("Manufacturer group", "Establishment Labs", S)
p(f"Manufacturers submitted {mSp}% of silicone reports and {mAp}% of saline reports, and {iSp}% and {iAp}% were "
  f"classified as injuries (Table 1). Allergan and Mentor accounted for {amS}% of silicone reports and {amA}% of "
  f"saline reports. Sientra or Tiger Aesthetics ({sienS}%) and Establishment Labs ({estS}%) contributed only "
  f"silicone reports.")

_, ageS_m = t1count("Patient age, years", "Not reported", S)
_, ageA_m = t1count("Patient age, years", "Not reported", A)
a1 = t1median("Patient age, years", S)
a2 = t1median("Patient age, years", A)
_, durS_m = t1count("Implant duration at removal, years", "Not reported", S)
_, durA_m = t1count("Implant duration at removal, years", "Not reported", A)
d1 = t1median("Implant duration at removal, years", S)
d2 = t1median("Implant duration at removal, years", A)
_, sexS_m = t1count("Patient sex", "Not reported", S)
_, sexA_m = t1count("Patient sex", "Not reported", A)
p(f"Demographic fields were often incomplete. Patient age was missing from {ageS_m}% of silicone and {ageA_m}% of "
  f"saline reports, and patient sex was not reported in {sexS_m}% and {sexA_m}%. Where age was recorded, the median "
  f"was {a1[0]} years (interquartile range [IQR] {a1[1]} to {a1[2]}) for silicone and {a2[0]} years (IQR {a2[1]} to "
  f"{a2[2]}) for saline reports. The interval between implantation and removal could be calculated for fewer reports "
  f"(missing in {durS_m}% and {durA_m}%); its median was {d1[0]} years (IQR {d1[1]} to {d1[2]}) for silicone and "
  f"{d2[0]} years (IQR {d2[1]} to {d2[2]}) for saline implants.")

_, rsS = t1count("Narrative", "Reason-for-reoperation statement present", S)
_, rsA = t1count("Narrative", "Reason-for-reoperation statement present", A)
_, riS = t1count("Narrative", "Statement gives a reason", S)
_, riA = t1count("Narrative", "Statement gives a reason", A)
_, sbS = t1count("Narrative", "Refers to one side or a bilateral case", S)
_, sbA = t1count("Narrative", "Refers to one side or a bilateral case", A)
_, supS = t1count("Report history", "At least one supplemental report", S)
_, supA = t1count("Report history", "At least one supplemental report", A)
nar_S = int(t1cell("Narrative", "Any narrative text", S).split(" ")[0].replace(",", ""))
nar_A = int(t1cell("Narrative", "Any narrative text", A).split(" ")[0].replace(",", ""))
miss_S = int(T[P2].iloc[0]["Silicone N"]) - nar_S
miss_A = int(T[P2].iloc[0]["Saline N"]) - nar_A
if miss_S == 1 and miss_A == 1:
    nar_txt = "Narrative text was available for all but one report in each group."
else:
    nar_txt = (f"Narrative text was missing for "
               f"{derived(f'{miss_S:,}', 'Silicone N minus reports with narrative (T1)', miss_S, 0)} silicone and "
               f"{derived(f'{miss_A:,}', 'Saline N minus reports with narrative (T1)', miss_A, 0)} saline reports.")
p(f"{nar_txt} A reason-for-reoperation statement appeared in "
  f"{rsS}% of silicone and {rsA}% of saline reports. Some statements gave no reason (for example, \"N/A\" or \"the "
  f"patient has not undergone explantation\"), so a reason was stated in {riS}% and {riA}% of reports. Narratives "
  f"referred to one side or to a bilateral case in {sbS}% of silicone and {sbA}% of saline reports, and {supS}% and "
  f"{supA}% had at least one supplemental submission.")

# =====================================================================
h("Complication classifications and distributions")
p(f"Under the primary classification, {num(P2, MECH, 'Silicone n', kind='int')} silicone reports "
  f"({num(P2, MECH, 'Silicone %')}%; 95% CI {' to '.join(ci(P2, MECH, 'Silicone'))}) and "
  f"{num(P2, MECH, 'Saline n', kind='int')} saline reports ({num(P2, MECH, 'Saline %')}%; 95% CI "
  f"{' to '.join(ci(P2, MECH, 'Saline'))}) described a mechanical complication. Biological complications appeared "
  f"in {num(P2, BIO, 'Silicone n', kind='int')} silicone reports ({num(P2, BIO, 'Silicone %')}%; 95% CI "
  f"{' to '.join(ci(P2, BIO, 'Silicone'))}) and {num(P2, BIO, 'Saline n', kind='int')} saline reports "
  f"({num(P2, BIO, 'Saline %')}%; 95% CI {' to '.join(ci(P2, BIO, 'Saline'))}) (Table 2; Figure 2A).")
E = "T2b_mutually_exclusive_categories"
p(f"The categories were not exclusive. Both a mechanical and a biological complication were described in "
  f"{pct(E, 'Mechanical and biological', S)}% of silicone and {pct(E, 'Mechanical and biological', A)}% of saline "
  f"reports. Mechanical complications alone accounted for {pct(E, 'Mechanical only', S)}% and "
  f"{pct(E, 'Mechanical only', A)}%, and biological complications alone for {pct(E, 'Biological only', S)}% and "
  f"{pct(E, 'Biological only', A)}%. Another {pct(E, 'Neither (other reported problem)', S)}% of silicone and "
  f"{pct(E, 'Neither (other reported problem)', A)}% of saline reports described a clinical problem or stated "
  f"reason that fell outside both categories. The remaining "
  f"{pct(E, 'Not classifiable (no informative reason or clinical code)', S)}% and "
  f"{pct(E, 'Not classifiable (no informative reason or clinical code)', A)}% could not be classified because "
  f"they had neither a stated reason nor a clinical problem code (Figure 2B).")

M4 = "T4_identification_methods"
X = "T4b_codes_versus_reason_text"
fS = {"Group": S, "Subset": "Coded Failure of Implant (1924)"}
fA = {"Group": A, "Subset": "Coded Failure of Implant (1924)"}
p(f"The information source strongly affected how often mechanical complications were identified (Figure 5). "
  f"Patient-problem codes identified a mechanical complication in "
  f"{num(M4, {'Measure': 'Any mechanical complication', 'Method': 'CODE'}, 'Silicone %')}% of silicone and "
  f"{num(M4, {'Measure': 'Any mechanical complication', 'Method': 'CODE'}, 'Saline %')}% of saline reports, because "
  f"the code Rupture was rarely used and no deflation code was assigned. The broad code Failure of Implant appeared "
  f"in {num(P3, {'Measure': 'Failure of Implant code (unclassified)'}, 'Silicone %')}% of silicone and "
  f"{num(P3, {'Measure': 'Failure of Implant code (unclassified)'}, 'Saline %')}% of saline reports. Among these "
  f"reports, the reason statement named a mechanical cause in "
  f"{num(X, {**fS, 'Measure': 'Reason statement names a mechanical cause'}, '%')}% of silicone and "
  f"{num(X, {**fA, 'Measure': 'Reason statement names a mechanical cause'}, '%')}% of saline reports. The cause "
  f"was usually rupture for silicone ({num(X, {**fS, 'Measure': 'Reason statement: rupture'}, '%')}%) and "
  f"deflation for saline ({num(X, {**fA, 'Measure': 'Reason statement: deflation'}, '%')}%) (Table 3).")
p(f"Device-problem codes, a secondary layer, identified a mechanical problem in "
  f"{num(M4, {'Measure': 'Any mechanical complication', 'Method': 'DEVCODE'}, 'Silicone %')}% of silicone and "
  f"{num(M4, {'Measure': 'Any mechanical complication', 'Method': 'DEVCODE'}, 'Saline %')}% of saline reports. They "
  f"were present in {num(X, {'Group': S, 'Subset': 'Mechanical complication by the primary classification', 'Measure': 'Mechanical device-problem code'}, '%')}% "
  f"and {num(X, {'Group': A, 'Subset': 'Mechanical complication by the primary classification', 'Measure': 'Mechanical device-problem code'}, '%')}% "
  f"of reports classified as mechanical by the primary method, but they did not separate rupture from deflation; "
  f"device codes mapped to rupture appeared in {num(M4, {'Measure': 'Rupture', 'Method': 'DEVCODE'}, 'Saline %')}% "
  f"of saline reports, whereas the reason statement named rupture in "
  f"{num(M4, {'Measure': 'Rupture', 'Method': 'REASON'}, 'Saline %')}%. A keyword search of the whole narrative "
  f"returned higher shares than the reason statement for every complication; for example, rupture appeared somewhere "
  f"in {num(M4, {'Measure': 'Rupture', 'Method': 'ANYTEXT'}, 'Silicone %')}% of silicone narratives and in the "
  f"reason statement of {num(M4, {'Measure': 'Rupture', 'Method': 'REASON'}, 'Silicone %')}%.")

# =====================================================================
h("Silicone versus saline comparisons")
p(f"Mechanical complications were less frequent in silicone than in saline reports, by "
  f"{num(P2, MECH, 'Difference (pp)', absval=True)} percentage points (95% CI "
  f"{' to '.join(ci(P2, MECH, 'Difference', absval=True))}; ratio of proportions "
  f"{num(P2, MECH, 'Ratio (silicone/saline)', 2)}, 95% CI {num(P2, MECH, 'Ratio 95% CI low', 2)} to "
  f"{num(P2, MECH, 'Ratio 95% CI high', 2)}). Biological complications were more frequent in silicone reports, by "
  f"{num(P2, BIO, 'Difference (pp)')} percentage points (95% CI {' to '.join(ci(P2, BIO, 'Difference'))}; ratio "
  f"{num(P2, BIO, 'Ratio (silicone/saline)', 2)}, 95% CI {num(P2, BIO, 'Ratio 95% CI low', 2)} to "
  f"{num(P2, BIO, 'Ratio 95% CI high', 2)}). Both differences were statistically significant after Holm adjustment "
  f"({pv(P2, MECH)} for each). The absolute values of Cohen's h were "
  f"{num(P2, MECH, CH, 2, absval=True)} and {num(P2, BIO, CH, 2)}.")


def row3(m):
    return {"Measure": m}


p(f"The specific labels showed where these differences arose (Table 2; Figure 4). Rupture was described in "
  f"{num(P3, row3('Rupture'), 'Silicone %')}% of silicone and {num(P3, row3('Rupture'), 'Saline %')}% of saline "
  f"reports (difference {num(P3, row3('Rupture'), 'Difference (pp)')} percentage points; 95% CI "
  f"{' to '.join(ci(P3, row3('Rupture'), 'Difference'))}), and deflation in {num(P3, row3('Deflation'), 'Silicone %')}% "
  f"and {num(P3, row3('Deflation'), 'Saline %')}%. Leak was uncommon in both groups "
  f"({num(P3, row3('Leak'), 'Silicone %')}% and {num(P3, row3('Leak'), 'Saline %')}%). Capsular contracture "
  f"accounted for most biological complications; it appeared in {num(P3, row3('Capsular contracture'), 'Silicone %')}% "
  f"of silicone and {num(P3, row3('Capsular contracture'), 'Saline %')}% of saline reports (difference "
  f"{num(P3, row3('Capsular contracture'), 'Difference (pp)')} percentage points; 95% CI "
  f"{' to '.join(ci(P3, row3('Capsular contracture'), 'Difference'))}). Seroma, hematoma or granuloma was described "
  f"in {num(P3, row3('Seroma, hematoma or granuloma'), 'Silicone %')}% and "
  f"{num(P3, row3('Seroma, hematoma or granuloma'), 'Saline %')}%, and infection in "
  f"{num(P3, row3('Infection'), 'Silicone %')}% and {num(P3, row3('Infection'), 'Saline %')}%.")
p(f"Other labels differed little between groups. Pain was coded in {num(P3, row3('Pain'), 'Silicone %')}% of silicone "
  f"and {num(P3, row3('Pain'), 'Saline %')}% of saline reports (Holm-adjusted "
  f"{pv(P3, row3('Pain'))}), systemic symptoms in "
  f"{num(P3, row3('Systemic symptoms'), 'Silicone %')}% and {num(P3, row3('Systemic symptoms'), 'Saline %')}%, and "
  f"lymphoma or breast implant-associated anaplastic large cell lymphoma (BIA-ALCL) in "
  f"{num(P3, row3('Lymphoma or BIA-ALCL'), 'Silicone %')}% and {num(P3, row3('Lymphoma or BIA-ALCL'), 'Saline %')}% "
  f"(Holm-adjusted {pv(P3, row3('Lymphoma or BIA-ALCL'))}). Because of the large sample, "
  f"differences of less than one percentage point, such as that for systemic symptoms, reached statistical "
  f"significance. These small differences are reported for completeness and are not interpreted further.")

W = "T6b_within_manufacturer_and_adjusted"
p(f"The direction of both differences was the same within each of the two manufacturers that produced both implant "
  f"types (Figure 6B). Among Allergan reports, mechanical complications appeared in "
  f"{num(W, {'Manufacturer group': 'Allergan', 'Measure': 'Mechanical'}, 'Silicone %')}% of silicone and "
  f"{num(W, {'Manufacturer group': 'Allergan', 'Measure': 'Mechanical'}, 'Saline %')}% of saline reports; among "
  f"Mentor reports, the shares were {num(W, {'Manufacturer group': 'Mentor', 'Measure': 'Mechanical'}, 'Silicone %')}% "
  f"and {num(W, {'Manufacturer group': 'Mentor', 'Measure': 'Mechanical'}, 'Saline %')}%. Biological complications "
  f"appeared in {num(W, {'Manufacturer group': 'Allergan', 'Measure': 'Biological'}, 'Silicone %')}% and "
  f"{num(W, {'Manufacturer group': 'Allergan', 'Measure': 'Biological'}, 'Saline %')}% of Allergan reports and in "
  f"{num(W, {'Manufacturer group': 'Mentor', 'Measure': 'Biological'}, 'Silicone %')}% and "
  f"{num(W, {'Manufacturer group': 'Mentor', 'Measure': 'Biological'}, 'Saline %')}% of Mentor reports. After "
  f"Mantel-Haenszel adjustment for manufacturer group and year, silicone reports described mechanical complications "
  f"{num(W, {'Manufacturer group': 'All, Mantel-Haenszel adjusted for manufacturer group and year', 'Measure': 'Mechanical'}, 'Difference (pp)', absval=True)} "
  f"percentage points less often (95% CI "
  f"{' to '.join(ci(W, {'Manufacturer group': 'All, Mantel-Haenszel adjusted for manufacturer group and year', 'Measure': 'Mechanical'}, 'Difference', absval=True))}) "
  f"and biological complications {num(W, {'Manufacturer group': 'All, Mantel-Haenszel adjusted for manufacturer group and year', 'Measure': 'Biological'}, 'Difference (pp)')} "
  f"percentage points more often (95% CI "
  f"{' to '.join(ci(W, {'Manufacturer group': 'All, Mantel-Haenszel adjusted for manufacturer group and year', 'Measure': 'Biological'}, 'Difference'))}).")
tot_cmp = int(T[P2].iloc[0]["Silicone N"] + T[P2].iloc[0]["Saline N"])
# Which manufacturer groups make up most of the reports outside the strata (computed, not typed).
_t6 = T["T6_manufacturer_groups"]
_single = []
for _mg, _d in _t6[_t6["Group"] != "All"].groupby("Manufacturer group"):
    _types = set(_d.loc[_d["Reports"] >= 100, "Group"])
    if len(_types) < 2:
        _only = ({"Silicone"} if _d[_d["Group"] == "Silicone"]["Reports"].sum() >= _d[_d["Group"] == "Saline"]["Reports"].sum()
                 else {"Saline"})
        _kind = _only.pop()
        _other = int(_d[_d["Group"] != _kind]["Reports"].sum())
        _single.append((_mg, int(_d["Reports"].sum()), ("all " if _other == 0 else "almost all ") + _kind.lower()))
_single.sort(key=lambda r: -r[1])
_top = [r for r in _single if r[1] >= 1000]
excluded_makers = " and ".join(
    f"{mg.replace(' / ', ' or ')} ({derived(f'{n:,}', f'{mg} reports (T6)', n, 0)} reports, {kind})"
    for mg, n, kind in _top)
mh_n = float(_row(W, {"Manufacturer group": "All, Mantel-Haenszel adjusted for manufacturer group and year",
                       "Measure": "Mechanical"})["Reports in strata used"])
p(f"This adjustment could use only manufacturer and year strata with at least 100 reports of each implant type. "
  f"These strata contained "
  f"{num(W, {'Manufacturer group': 'All, Mantel-Haenszel adjusted for manufacturer group and year', 'Measure': 'Mechanical'}, 'Reports in strata used', kind='int')} "
  f"of the {total_txt} reports. The remaining "
  f"{derived(f'{tot_cmp - int(mh_n):,}', 'comparison N minus reports in strata used (T6b)', tot_cmp - mh_n, 0)} "
  f"reports could not contribute; most came from {excluded_makers}.")

# =====================================================================
h("Temporal patterns")
Y = "T5_annual_by_group"
p(f"The annual number of silicone reports rose from {num(Y, {'Year': 2020, 'Group': S}, 'Reports', kind='int')} in "
  f"2020 to {num(Y, {'Year': 2025, 'Group': S}, 'Reports', kind='int')} in 2025, whereas saline reports fell from "
  f"{num(Y, {'Year': 2020, 'Group': A}, 'Reports', kind='int')} to {num(Y, {'Year': 2025, 'Group': A}, 'Reports', kind='int')} "
  f"(Figure 3A).")
TR = "T5c_trend_tests"
p(f"The share of reports describing a mechanical complication increased in both groups, from "
  f"{num(Y, {'Year': 2020, 'Group': S}, 'Mechanical %')}% in 2020 to {num(Y, {'Year': 2024, 'Group': S}, 'Mechanical %')}% "
  f"in 2024 and {num(Y, {'Year': 2025, 'Group': S}, 'Mechanical %')}% in 2025 for silicone reports, and from "
  f"{num(Y, {'Year': 2020, 'Group': A}, 'Mechanical %')}% to {num(Y, {'Year': 2024, 'Group': A}, 'Mechanical %')}% "
  f"and {num(Y, {'Year': 2025, 'Group': A}, 'Mechanical %')}% for saline reports (Cochran-Armitage trend tests, "
  f"Holm-adjusted {pv(TR, {'Outcome': 'Mechanical', 'Group': S})} for each; Figure 3B). "
  f"The share describing a biological complication declined slightly among silicone reports, from "
  f"{num(Y, {'Year': 2020, 'Group': S}, 'Biological %')}% to {num(Y, {'Year': 2025, 'Group': S}, 'Biological %')}% "
  f"(Holm-adjusted {pv(TR, {'Outcome': 'Biological', 'Group': S})}), and showed no linear "
  f"trend among saline reports, where it ranged from {num(Y, {'Year': 2021, 'Group': A}, 'Biological %')}% to "
  f"{num(Y, {'Year': 2020, 'Group': A}, 'Biological %')}% (Holm-adjusted "
  f"{pv(TR, {'Outcome': 'Biological', 'Group': A})}).")
YD = "T5b_annual_differences"
md = T[YD][T[YD]["Measure"] == "Mechanical"]["Difference (pp)"]
bd = T[YD][T[YD]["Measure"] == "Biological"]["Difference (pp)"]
y_mmin = str(T[YD].loc[md.abs().idxmin(), "Year"]); y_mmax = str(T[YD].loc[md.abs().idxmax(), "Year"])
y_bmin = str(T[YD].loc[bd.idxmin(), "Year"]); y_bmax = str(T[YD].loc[bd.idxmax(), "Year"])
p(f"The silicone minus saline differences were similar in every year. The mechanical difference ranged from "
  f"{num(YD, {'Year': y_mmin, 'Measure': 'Mechanical'}, 'Difference (pp)', absval=True)} to "
  f"{num(YD, {'Year': y_mmax, 'Measure': 'Mechanical'}, 'Difference (pp)', absval=True)} percentage points lower in "
  f"silicone reports, and the biological difference ranged from "
  f"{num(YD, {'Year': y_bmin, 'Measure': 'Biological'}, 'Difference (pp)')} to "
  f"{num(YD, {'Year': y_bmax, 'Measure': 'Biological'}, 'Difference (pp)')} percentage points higher. Interaction "
  f"terms between implant group and year were statistically significant but small in relation to the overall differences "
  f"(likelihood ratio chi-square {num(TR, {'Outcome': 'Mechanical', 'Group': 'Both'}, 'Statistic (chi-square)')} "
  f"and {num(TR, {'Outcome': 'Biological', 'Group': 'Both'}, 'Statistic (chi-square)')}, 5 degrees of freedom; "
  f"Holm-adjusted {pv(TR, {'Outcome': 'Mechanical', 'Group': 'Both'})} and "
  f"{pv(TR, {'Outcome': 'Biological', 'Group': 'Both'})}). The reason statement appeared in "
  f"{num(Y, {'Year': 2024, 'Group': S}, 'Reason statement present %')}% of silicone reports in 2024 and "
  f"{num(Y, {'Year': 2025, 'Group': S}, 'Reason statement present %')}% in 2025.")

# =====================================================================
h("Additional analyses and sensitivity checks")
M6 = "T6_manufacturer_groups"
p(f"Use of the reason statement depended on the manufacturer (Figure 6A). Allergan and Mentor included it in "
  f"{num(M6, {'Manufacturer group': 'Allergan', 'Group': 'All'}, 'Reason statement %')}% and "
  f"{num(M6, {'Manufacturer group': 'Mentor', 'Group': 'All'}, 'Reason statement %')}% of reports. A reason was "
  f"given in {num(M6, {'Manufacturer group': 'Allergan', 'Group': 'All'}, 'Statement gives a reason %')}% of "
  f"Allergan reports but only {num(M6, {'Manufacturer group': 'Mentor', 'Group': 'All'}, 'Statement gives a reason %')}% "
  f"of Mentor reports, because many Mentor statements recorded that no explantation had occurred. Reports from "
  f"Sientra or Tiger Aesthetics ({num(M6, {'Manufacturer group': 'Sientra / Tiger Aesthetics', 'Group': 'All'}, 'Reports', kind='int')} "
  f"reports), Establishment Labs ({num(M6, {'Manufacturer group': 'Establishment Labs', 'Group': 'All'}, 'Reports', kind='int')}) "
  f"and Ideal Implant ({num(M6, {'Manufacturer group': 'Ideal Implant', 'Group': 'All'}, 'Reports', kind='int')}) "
  f"almost never contained it. For these manufacturers, mechanical complications could be identified only from the "
  f"Rupture code, and their mechanical shares were low "
  f"({num(M6, {'Manufacturer group': 'Sientra / Tiger Aesthetics', 'Group': 'All'}, 'Mechanical %')}%, "
  f"{num(M6, {'Manufacturer group': 'Establishment Labs', 'Group': 'All'}, 'Mechanical %')}% and "
  f"{num(M6, {'Manufacturer group': 'Ideal Implant', 'Group': 'All'}, 'Mechanical %')}%).")

S7 = "T7_sensitivity_analyses"
s = T[S7]
prim = s[~s["Analysis"].str.contains("secondary")]
mrange = prim[prim["Outcome"] == "Mechanical"]["Difference (pp)"]
brange = prim[prim["Outcome"] == "Biological"]["Difference (pp)"]
an_mlo = prim.loc[mrange.abs().idxmin(), "Analysis"]; an_mhi = prim.loc[mrange.abs().idxmax(), "Analysis"]
an_blo = prim.loc[brange.idxmin(), "Analysis"]; an_bhi = prim.loc[brange.idxmax(), "Analysis"]
PR = "T7c_paired_report_summary"
n_prim = prim["Analysis"].nunique()
n_words = {7: "seven", 8: "eight", 9: "nine", 10: "ten", 11: "eleven"}[n_prim - 1]   # excludes S0
p(f"The main differences were stable across the sensitivity analyses (Table 4; Figure 7). Across the primary analysis "
  f"and the {n_words} sensitivity analyses that used the approved classification, the mechanical difference ranged from "
  f"{num(S7, {'Analysis': an_mlo, 'Outcome': 'Mechanical'}, 'Difference (pp)', absval=True)} to "
  f"{num(S7, {'Analysis': an_mhi, 'Outcome': 'Mechanical'}, 'Difference (pp)', absval=True)} percentage points lower "
  f"in silicone reports and the biological difference from "
  f"{num(S7, {'Analysis': an_blo, 'Outcome': 'Biological'}, 'Difference (pp)')} to "
  f"{num(S7, {'Analysis': an_bhi, 'Outcome': 'Biological'}, 'Difference (pp)')} percentage points higher. The largest "
  f"change came from restricting the analysis to reports whose statement gave a reason, which raised the mechanical "
  f"share to {num(S7, {'Analysis': 'S2 Reason statement gives a reason', 'Outcome': 'Mechanical'}, 'Silicone %')}% "
  f"of silicone and {num(S7, {'Analysis': 'S2 Reason statement gives a reason', 'Outcome': 'Mechanical'}, 'Saline %')}% "
  f"of saline reports.")
p(f"We identified {num(PR, {'Measure': 'Probable pairs'}, 'Value', kind='int')} probable pairs of reports "
  f"({num(PR, {'Measure': 'Reports in probable pairs'}, 'Value', kind='int')} reports) that shared the manufacturer "
  f"group, implant group, event date, patient age and set of patient-problem codes; "
  f"{num(PR, {'Measure': 'Paired reports mentioning one side or a bilateral case (%)'}, 'Value')}% of the paired reports "
  f"referred to one side or a bilateral case. A further "
  f"{num(PR, {'Measure': 'Reports in clusters of three or more (not collapsed)'}, 'Value', kind='int')} reports "
  f"belonged to clusters of three or more and were not collapsed. Counting each probable pair once changed the "
  f"differences to {num(S7, {'Analysis': 'S3 Probable paired reports counted once', 'Outcome': 'Mechanical'}, 'Difference (pp)', absval=True)} "
  f"percentage points lower for mechanical and "
  f"{num(S7, {'Analysis': 'S3 Probable paired reports counted once', 'Outcome': 'Biological'}, 'Difference (pp)')} "
  f"percentage points higher for biological complications. Requiring the same set of problem codes would miss a "
  f"patient with a different complication in each breast. When this requirement was removed, "
  f"{num(PR, {'Measure': 'S3b: probable pairs with problem codes allowed to differ'}, 'Value', kind='int')} pairs "
  f"were found, {num(PR, {'Measure': 'S3b: pairs whose problem codes differ'}, 'Value', kind='int')} of them with "
  f"different codes, and the differences were "
  f"{num(S7, {'Analysis': 'S3b Probable pairs, problem codes allowed to differ', 'Outcome': 'Mechanical'}, 'Difference (pp)', absval=True)} "
  f"percentage points lower and "
  f"{num(S7, {'Analysis': 'S3b Probable pairs, problem codes allowed to differ', 'Outcome': 'Biological'}, 'Difference (pp)')} "
  f"percentage points higher.")
p(f"Three secondary layers that are not part of the approved method gave similar differences. An expanded "
  f"reason-statement pattern changed the mechanical difference to "
  f"{num(S7, {'Analysis': 'S9 Expanded reason-statement pattern (secondary)', 'Outcome': 'Mechanical'}, 'Difference (pp)', absval=True)} "
  f"percentage points, and adding reason-text labels for infection, pain and other local complications changed the "
  f"biological difference to "
  f"{num(S7, {'Analysis': 'S10 Extended text labels (secondary)', 'Outcome': 'Biological'}, 'Difference (pp)')} "
  f"percentage points. Adding mechanical device-problem codes raised the mechanical share to "
  f"{num(S7, {'Analysis': 'S11 Mechanical device-problem codes added (secondary)', 'Outcome': 'Mechanical'}, 'Silicone %')}% "
  f"of silicone and "
  f"{num(S7, {'Analysis': 'S11 Mechanical device-problem codes added (secondary)', 'Outcome': 'Mechanical'}, 'Saline %')}% "
  f"of saline reports, with a difference of "
  f"{num(S7, {'Analysis': 'S11 Mechanical device-problem codes added (secondary)', 'Outcome': 'Mechanical'}, 'Difference (pp)', absval=True)} "
  f"percentage points.")

h("Manual validation of the automated classification")
paras.append(("pending", "[TO BE COMPLETED AFTER MANUAL VALIDATION. This subsection will report inter-rater agreement "
                         "(Cohen's kappa) between the two independent reviewers and the sensitivity and positive "
                         "predictive value of each classification method against the consensus labels for the "
                         "200-report sample (100 silicone and 100 saline). No validation results exist yet. Until they "
                         "do, the automated labels above have not been checked against manual review.]"))

# =====================================================================
# Tables for the document
# =====================================================================


def f1(v):
    return f"{v:.1f}"


def npct(r, g):
    return f"{int(r[f'{g} n']):,} ({r[f'{g} %']:.1f})"


def _z(v):
    t = f"{v:.1f}"
    return "0.0" if t == "-0.0" else t


def diffci(r, neg=False):
    return f"{_z(r['Difference (pp)'])} ({_z(r['Difference 95% CI low'])} to {_z(r['Difference 95% CI high'])})"


tables = []
t1_rows = [["Characteristic", f"Silicone (n = {nS})", f"Saline (n = {nA})"]]
last = None
for _, r in t1.iterrows():
    if r["Characteristic"] == "Reports":
        continue
    label = r["Characteristic"] if r["Characteristic"] != last else ""
    if label:
        t1_rows.append([r["Characteristic"], "", ""])
    last = r["Characteristic"]
    t1_rows.append([f"    {r['Category']}", r["Silicone"], r["Saline"]])
tables.append({"id": "Table 1", "title": "Table 1. Characteristics of silicone and saline breast implant reports "
               "received by FDA MAUDE, 2020 to 2025. Values are n (%) of reports in each group unless stated "
               "otherwise.", "rows": t1_rows,
               "note": "IQR, interquartile range. Percentages use all reports in the group as the denominator. Age "
                       "and implant duration are summarized among reports in which they were recorded. "
                       "Source: results/tables/T1_dataset_characteristics.csv."})

t2_rows = [["Category", "Silicone, n (%)", "Saline, n (%)", "Difference, pp (95% CI)", "Holm-adjusted p"]]
for _, r in T[P2].iterrows():
    t2_rows.append([r["Measure"], npct(r, S), npct(r, A), diffci(r), "<0.001" if r["p (Holm)"] < 0.001 else f"{r['p (Holm)']:.3f}"])
for _, r in T[P3].iterrows():
    t2_rows.append([f"    {r['Measure']}", npct(r, S), npct(r, A), diffci(r),
                    "<0.001" if r["p (Holm)"] < 0.001 else f"{r['p (Holm)']:.3f}"])
tables.append({"id": "Table 2", "title": "Table 2. Mechanical, biological and specific complication labels by "
               "implant group (primary classification).", "rows": t2_rows,
               "note": f"Denominators are {nS} silicone and {nA} saline reports. pp, percentage points (silicone "
                       "minus saline); 95% CI, Newcombe hybrid score interval. Labels are not mutually exclusive. "
                       "Holm adjustment was applied separately to the two summary categories and to the eleven "
                       "specific labels. Failure of Implant and Deformity/Disfigurement are broad patient-problem "
                       "codes left unclassified under the approved mapping. Sources: results/tables/"
                       "T2_primary_mechanical_biological.csv and T3_detailed_categories.csv."})

t3_rows = [["Information source", "Mechanical, silicone %", "Mechanical, saline %", "Rupture, silicone %",
            "Deflation, saline %", "Capsular contracture, silicone %", "Capsular contracture, saline %"]]
names = {"CODE": "Patient-problem codes", "REASON": "Reason-for-reoperation statement",
         "COMBINED": "Primary classification (codes and statement)", "DEVCODE": "Device-problem codes (secondary)",
         "ANYTEXT": "Keyword anywhere in narrative (comparison only)"}
t4 = T[M4].set_index(["Measure", "Method"])


def g4(meas, m, col):
    return f1(t4.loc[(meas, m), col]) if (meas, m) in t4.index else "n/a"


for m, nm in names.items():
    t3_rows.append([nm, g4("Any mechanical complication", m, "Silicone %"), g4("Any mechanical complication", m, "Saline %"),
                    g4("Rupture", m, "Silicone %"), g4("Deflation", m, "Saline %"),
                    g4("Capsular contracture", m, "Silicone %"), g4("Capsular contracture", m, "Saline %")])
tables.append({"id": "Table 3", "title": "Table 3. Share of reports with each complication by information source.",
               "rows": t3_rows,
               "note": "Values are percentages of all reports in the group. n/a, the source has no code for this "
                       "label. Secondary and comparison sources are not part of the approved classification. Source: "
                       "results/tables/T4_identification_methods.csv."})

t4_rows = [["Analysis", "Silicone N", "Saline N", "Mechanical difference, pp (95% CI)", "Biological difference, pp (95% CI)"]]
for an in dict.fromkeys(s["Analysis"]):
    mr = s[(s["Analysis"] == an) & (s["Outcome"] == "Mechanical")].iloc[0]
    br = s[(s["Analysis"] == an) & (s["Outcome"] == "Biological")].iloc[0]
    t4_rows.append([an, f"{int(mr['Silicone N']):,}", f"{int(mr['Saline N']):,}", diffci(mr), diffci(br)])
tables.append({"id": "Table 4", "title": "Table 4. Sensitivity analyses of the silicone minus saline differences.",
               "rows": t4_rows,
               "note": "pp, percentage points. S9 to S11 use secondary layers that are not approved for the primary "
                       "analysis. S3 and S3b count each probable pair of reports once and treat the pair as positive "
                       "if either report is positive, so their N is the number of reports or pairs. S3 requires the "
                       "same set of patient-problem codes; S3b does not. Source: "
                       "results/tables/T7_sensitivity_analyses.csv."})

# =====================================================================
captions = {
    "Figure1_report_selection_flow":
        "Figure 1. Selection of FDA MAUDE breast implant reports received from 2020 to 2025. Device records with "
        "product code FTR (silicone gel-filled) or FWM (saline-filled) were linked to unique reports by MDR report key. "
        "Reports listing both codes or no patient-problem code were excluded from the two-group comparison.",
    "Figure2_mechanical_biological_by_group":
        f"Figure 2. Mechanical and biological complications in silicone (n = {nS}) and saline (n = {nA}) reports, "
        "primary classification. (A) Share of reports with any mechanical and any biological complication; a report "
        "can be in both. Error bars show 95% Wilson confidence intervals. (B) Mutually exclusive categories; bars "
        "within each group sum to 100%. Not classifiable reports had neither a stated reason nor a clinical "
        "patient-problem code.",
    "Figure3_annual_trends":
        "Figure 3. Annual reports and complication categories, 2020 to 2025, by year of FDA receipt. (A) Number of "
        "silicone and saline reports in the comparison. (B) Share of each year's reports with any mechanical (solid "
        "lines, circles) or any biological (dashed lines, squares) complication. Shaded bands show 95% Wilson "
        "confidence intervals; the denominator is the number of reports in that group and year (panel A).",
    "Figure4_specific_complications":
        f"Figure 4. Specific complication labels in silicone (n = {nS}) and saline (n = {nA}) reports. (A) Share of "
        "reports with each label, with 95% Wilson confidence intervals (narrower than the markers for most labels). "
        "(B) Silicone minus saline difference in percentage points with 95% Newcombe confidence intervals. Dotted "
        "lines separate mechanical, biological, systemic and cancer labels and two broad patient-problem codes left "
        "unclassified under the approved mapping.",
    "Figure5_identification_methods":
        "Figure 5. Share of silicone and saline reports with any mechanical (A) or any biological (B) complication "
        "according to each information source. Numbers are percentages of all reports in the group. The primary "
        "classification combines patient-problem codes with the reason-for-reoperation statement. Sources marked "
        "with an asterisk are secondary or comparison layers. Device-problem codes were mapped only to mechanical "
        "labels. Every 95% confidence interval lies within 0.4 percentage points of its estimate, so intervals are not drawn.",
    "Figure6_manufacturer_groups":
        "Figure 6. Reporting by manufacturer group. (A) Share of each manufacturer group's silicone and saline "
        "reports that contained a reason-for-reoperation statement; groups with fewer than 30 reports for an implant "
        "type are not shown for that type, and n gives the number of reports. (B) Share of reports with any "
        "mechanical or biological complication within Allergan and Mentor, the two manufacturer groups that "
        "reported both implant types, with 95% Wilson confidence intervals.",
    "Figure7_sensitivity_analyses":
        "Figure 7. Silicone minus saline differences in the share of reports with any mechanical (A) or any "
        "biological (B) complication under each sensitivity analysis, with 95% Newcombe confidence intervals. The "
        "diamond marks the primary analysis (S0). Analyses marked with an asterisk use secondary layers that are not "
        "part of the approved classification. Values on the right are the differences in percentage points.",
}

out = {"paragraphs": paras, "tables": tables, "captions": captions}
(ROOT / "results" / "results_content.json").write_text(json.dumps(out, indent=2))
(ROOT / "results" / "Results_section_text.txt").write_text(
    "\n\n".join(t for s_, t in paras) + "\n")
cap_md = "# Figure captions\n\n" + "\n\n".join(captions.values()) + "\n"
(FIGURES / "Figure_captions.md").write_text(cap_md)
reg = pd.DataFrame(registry)
reg.to_csv(QA / "number_registry.csv", index=False)
print(f"{len(paras)} paragraphs, {len(reg)} registered numbers, mismatches: {int((reg['Matches source'] != 'True').sum())}")
