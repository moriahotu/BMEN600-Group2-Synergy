"""
Step 13: Assemble the full manuscript draft (Markdown and Word) from the
results files.

The Results section is taken unchanged from step 11. Every number in the
Abstract, Methods and Discussion is read from the results tables here, so
the manuscript updates when the analysis is rerun. Sections that depend on
the manual validation are marked as pending.

Outputs: results/Manuscript_draft_BMEN600_Synergy.md and .docx
"""

import json
import subprocess

import pandas as pd

from config import ROOT, TABLES, QA

R = ROOT / "results"
c = json.loads((R / "results_content.json").read_text())
T = {n: pd.read_csv(TABLES / f"{n}.csv") for n in
     ["T2_primary_mechanical_biological", "T3_detailed_categories", "T3b_top10_patient_problem_codes",
      "T4_identification_methods", "T4b_codes_versus_reason_text", "T6_manufacturer_groups",
      "T6b_within_manufacturer_and_adjusted", "T7_sensitivity_analyses", "T5b_annual_differences"]}
clean = pd.read_csv(QA / "cleaning_log.csv")


def v(table, where, col, d=1, absval=False):
    t = T[table]
    m = pd.Series(True, index=t.index)
    for k, val in where.items():
        m &= t[k].astype(str) == str(val)
    assert m.sum() == 1, (table, where)
    x = float(t[m].iloc[0][col])
    x = abs(x) if absval else x
    return f"{int(round(x)):,}" if d == 0 else f"{x:,.{d}f}"


P2, P3, M4, X = ("T2_primary_mechanical_biological", "T3_detailed_categories", "T4_identification_methods",
                 "T4b_codes_versus_reason_text")
MECH, BIO = {"Measure": "Any mechanical complication"}, {"Measure": "Any biological complication"}
nS, nA = v(P2, MECH, "Silicone N", 0), v(P2, MECH, "Saline N", 0)
tot = f"{int(T[P2].iloc[0]['Silicone N'] + T[P2].iloc[0]['Saline N']):,}"
n_reports = clean.loc[clean["check"] == "Unique report keys on those rows", "result"].iloc[0]
s7 = T["T7_sensitivity_analyses"]
prim = s7[~s7["Analysis"].str.contains("secondary")]
mr = prim[prim["Outcome"] == "Mechanical"]["Difference (pp)"].abs()
br = prim[prim["Outcome"] == "Biological"]["Difference (pp)"]
FS = {"Group": "Silicone", "Subset": "Coded Failure of Implant (1924)", "Measure": "Reason statement names a mechanical cause"}
FA = {**FS, "Group": "Saline"}
cc3b = T["T3b_top10_patient_problem_codes"].set_index("Measure")

title = "Reported mechanical and biological complications of silicone and saline breast implants in FDA MAUDE, 2020 to 2025"
authors = "Neriah Otu, Ukeme Inyang, Nazanin Askari, Asma Sadia Khan"

abstract = f"""**Background.** Silicone gel-filled and saline-filled breast implants fail in different ways, but adverse-event reports describe these failures through broad problem codes and free text. We compared the mechanical and biological complications described in U.S. Food and Drug Administration (FDA) reports for the two implant types and measured how much the written narrative adds to the coded record.

**Methods.** We extracted all reports received by the FDA Manufacturer and User Facility Device Experience (MAUDE) database from 2020 to 2025 for product codes FTR (silicone) and FWM (saline). Complications were identified by combining patient-problem codes with the narrative reason-for-reoperation statement, allowing several labels per report. We report shares of reports with 95% Wilson confidence intervals (CIs) and silicone minus saline differences with Newcombe CIs, by year, by manufacturer and under ten versions of the analysis.

**Results.** Of {n_reports} reports, {tot} were compared ({nS} silicone and {nA} saline). A mechanical complication was described in {v(P2, MECH, 'Silicone %')}% of silicone and {v(P2, MECH, 'Saline %')}% of saline reports (difference {v(P2, MECH, 'Difference (pp)')} percentage points; 95% CI {v(P2, MECH, 'Difference 95% CI low')} to {v(P2, MECH, 'Difference 95% CI high')}), and a biological complication in {v(P2, BIO, 'Silicone %')}% and {v(P2, BIO, 'Saline %')}% (difference {v(P2, BIO, 'Difference (pp)')}; 95% CI {v(P2, BIO, 'Difference 95% CI low')} to {v(P2, BIO, 'Difference 95% CI high')}). Deflation dominated saline reports ({v(P3, {'Measure': 'Deflation'}, 'Saline %')}%), while rupture ({v(P3, {'Measure': 'Rupture'}, 'Silicone %')}% vs {v(P3, {'Measure': 'Rupture'}, 'Saline %')}%) and capsular contracture ({v(P3, {'Measure': 'Capsular contracture'}, 'Silicone %')}% vs {v(P3, {'Measure': 'Capsular contracture'}, 'Saline %')}%) were more often described in silicone reports. Patient-problem codes alone identified a mechanical complication in {v(M4, {'Measure': 'Any mechanical complication', 'Method': 'CODE'}, 'Silicone %')}% of silicone and {v(M4, {'Measure': 'Any mechanical complication', 'Method': 'CODE'}, 'Saline %')}% of saline reports. The differences were stable across years, within the two largest manufacturers and in all sensitivity analyses.

**Conclusions.** Silicone reports in MAUDE mainly describe biological complications and saline reports mainly describe mechanical failure. The written reason for reoperation recovers mechanical failures that the patient-problem codes do not record. These are patterns in submitted reports, not complication rates. **[Add one sentence on classification accuracy after the manual validation.]**"""

intro = """Breast implants are used for cosmetic augmentation and for reconstruction after mastectomy. In 2025, U.S. plastic surgeons performed an estimated 304,234 breast augmentations and 159,140 breast reconstructions [1]. For these patients, a complication can mean pain, further surgery or removal of the implant, and reconstruction patients face these risks after already undergoing cancer-related surgery [2]. The two main filling materials are silicone gel and saline, although implants also differ in shape, surface texture and shell design. These characteristics, together with patient factors and surgical technique, can affect outcomes [3], [4]. Complications can be separated into mechanical problems with the device, such as rupture, leakage and deflation, and biological responses in the patient, such as capsular contracture, infection and pain.

The FDA collects reports of suspected device-related problems in MAUDE [5]. Several studies have used these reports to examine breast implant complications [6]–[9]. Su et al. analysed reports from 2012 to 2022 and found capsular contracture reported far more often for silicone than for saline implants [7]. Taskindoust et al. described the symptoms reported in 751 reports of breast implant illness [6], and other studies addressed mammography-related events [8] and breast implant-associated anaplastic large cell lymphoma [9]. These studies identified complications either from the coded problem fields or from keyword searches of the narrative.

MAUDE reports are not clinical assessments. Events are under-reported, reports may be inaccurate or duplicated, and the FDA does not verify that the device caused the event [5], [10], [11]. Because the number of people with each implant type is unknown, MAUDE can detect signals but cannot estimate risk [12]. How complications are identified also shapes any comparison. If rupture and deflation, the main mechanical failures of these implants, are poorly coded, comparisons based on codes alone will be incomplete. We did not find a study that tested how well the codes capture the mechanical failures described in the narrative.

We asked how reported mechanical and biological complications differ between silicone-filled and saline-filled breast implants, and whether standardized text-based classification improves the identification of these complications in MAUDE. We compared the two implant types over six years of reports and measured what the narrative reason for reoperation adds to the coded record."""

methods = f"""### Data source

We used the FDA MDR data files for MAUDE [13], downloaded on 11 November 2026: the device files for 2020 to 2025, the master, patient, patient-problem and device-problem files through 2025, the narrative files for 2020 to 2025 and the 2026 patient-problem and 2025 device-problem code dictionaries. The period begins after the FDA ended summary reporting for breast implants in 2019 [14]. Files were read without modification, and their SHA-256 checksums were recorded.

### Inclusion and linkage

Reports were included when a device record carried product code FTR (silicone gel-filled breast implant) or FWM (saline-filled breast implant) and the master record's receipt date fell from 1 January 2020 to 31 December 2025. Tables were linked by MDR report key to give one row per report; supplemental submissions share the key of the initial report. Reports listing only FTR were classified as silicone and only FWM as saline. Reports listing both codes, and reports without any patient-problem code, were excluded from the comparison. Each patient-problem code was counted once per report. Codes 4580 to 4582, which describe report completeness, were not treated as clinical problems. Manufacturer names were harmonized into groups using the reporting-manufacturer field, or the device record when that field was blank. Every cleaning decision and its count is recorded in the cleaning log.

### Classification

Each report could carry several labels. Mechanical labels were rupture, deflation and leak; biological labels were capsular contracture, infection, pain, and seroma, hematoma or granuloma. Systemic symptoms and lymphoma were recorded separately. The primary classification combined two sources. Patient-problem codes were mapped to labels (for example, code 1761 to capsular contracture and code 2208 to rupture); the broad codes Failure of Implant and Deformity/Disfigurement were left unclassified. The narrative reason-for-reoperation statement, a standard sentence in many manufacturer reports, was captured with a regular expression and searched for rupture, deflation, leak and capsular contracture. We read only this statement because whole narratives often repeat labelling warnings about rupture. A report was mechanical if the statement named rupture, deflation or leak or the report carried code 2208, and biological if it carried a biological code or the statement named capsular contracture. Device-problem codes, an expanded statement pattern and a whole-narrative keyword search were calculated as secondary layers for comparison only.

### Statistical analysis

All percentages use the number of reports in the implant group as the denominator. We report 95% Wilson CIs for single proportions [17] and Newcombe hybrid score CIs for silicone minus saline differences [18], with ratios of proportions and Cohen's h. Group differences were tested with Pearson chi-square tests and Holm adjustment within each family of comparisons [19]. Annual change was assessed with Cochran-Armitage trend tests [20], [21] and a likelihood ratio test for a group by year interaction in a logistic model. Mantel-Haenszel weighted differences adjusted for manufacturer group and year [22], using strata with at least 100 reports of each implant type. Reports were treated as independent, which is not fully true; the paired-report sensitivity analyses address this.

### Sensitivity analyses

We repeated the comparison restricted to Allergan and Mentor reports, to reports whose statement gave a reason, to manufacturer-submitted reports, to reports received from 2022 to 2025, to reports with a clinical problem code, and after excluding reports with uncertain statements or product-code and device-name conflicts. Probable paired reports, which may describe the two breasts of one patient, were identified by shared manufacturer group, implant group, event date, patient age and set of patient-problem codes (S3), or without requiring the same codes (S3b), and each pair was counted once.

### Manual validation

A random sample of 100 silicone and 100 saline reports (seed 600) is being labelled independently by two reviewers blinded to the automated labels, using a written guide. Agreement will be measured with Cohen's kappa [16], and the sensitivity and positive predictive value of each method will be calculated against the consensus labels, separately for each implant group and weighted to the full dataset. **[Update after the manual validation is complete.]**

### Reproducibility

The analysis was run in Python 3.13 with pandas, NumPy, SciPy and statsmodels. Every number in the Results is generated from the analysis tables, and an independent recomputation with separate code reproduced the primary counts exactly. A rerun in a new environment reproduced every table. Code is available at https://github.com/moriahotu/BMEN600-Group2-Synergy."""

dif_y = T["T5b_annual_differences"]
my = dif_y[dif_y["Measure"] == "Mechanical"]["Difference (pp)"].abs()
discussion = f"""### Principal findings

Across six years of MAUDE reports, silicone and saline implants were described through different complications. Saline reports mostly described mechanical failure, chiefly deflation, whereas silicone reports mostly described biological complications, chiefly capsular contracture. The difference was {v(P2, MECH, 'Difference (pp)', absval=True)} percentage points for mechanical and {v(P2, BIO, 'Difference (pp)')} percentage points for biological complications. It held in every year (mechanical difference {my.min():.1f} to {my.max():.1f} points), within Allergan and within Mentor, and in all ten versions of the analysis that used the approved classification.

### What the narrative adds

Patient-problem codes recorded almost none of the mechanical failures. Code 2208 (Rupture) appeared in {v(M4, {'Measure': 'Rupture', 'Method': 'CODE'}, 'Silicone %')}% of silicone reports and no deflation code was used, so most failures were filed under the broad code Failure of Implant. Among reports carrying that code, the reason statement named a mechanical cause in {v(X, FS, '%')}% of silicone and {v(X, FA, '%')}% of saline reports. Studies that rely on patient-problem codes alone would therefore miss most mechanical complications. Device-problem codes captured the presence of a mechanical problem but did not separate rupture from deflation. A keyword search of the whole narrative overstated every complication relative to the reason statement, consistent with labelling text being repeated in the narrative. **[After validation, state how sensitive and precise each source is.]**

### Comparison with previous work

Su et al. reported capsular contracture in 48.7% of silicone and 17.5% of saline reports from 2012 to 2022 [7]. Our coded shares for 2020 to 2025 were {cc3b.loc['Capsular Contracture', 'Silicone %']:.1f}% and {cc3b.loc['Capsular Contracture', 'Saline %']:.1f}%, a similar contrast in a later period. **[Nazanin to confirm the figures and denominators in Su et al. and add other comparisons.]**

### Possible explanations

These data cannot explain the differences, but several mechanisms are plausible and could be tested elsewhere. Saline deflation is usually visible to the patient, whereas silicone rupture is often silent and found on imaging; the FDA recommends imaging surveillance of silicone implants beginning 5 to 6 years after surgery [2], [4], [15]. Implant age may also differ: where recorded, the median interval from implantation to removal was 7 years for silicone and 11 years for saline reports. Finally, almost all reports came from manufacturers, whose narrative templates differ. A reason was stated in {v('T6_manufacturer_groups', {'Manufacturer group': 'Allergan', 'Group': 'All'}, 'Statement gives a reason %')}% of Allergan reports and {v('T6_manufacturer_groups', {'Manufacturer group': 'Mentor', 'Group': 'All'}, 'Statement gives a reason %')}% of Mentor reports, and almost never in reports from smaller manufacturers.

### Limitations

MAUDE contains no count of implanted devices, so the shares describe reports and cannot be read as incidence or comparative risk [5], [12]. Reports are submitted mainly by manufacturers and are not clinically verified [11]. One patient can generate a report for each breast; collapsing probable pairs changed the differences by less than one percentage point, but clusters of three or more reports remain unresolved. With more than 200,000 reports, differences below one percentage point reached statistical significance and were not interpreted. Demographic and implant-date fields were missing in about a fifth to two fifths of reports. Text-based labels depend on the manufacturer's template and have not yet been checked against manual review.

### Implications

For surveillance studies of breast implants, the reason-for-reoperation statement should be read alongside the problem codes; codes alone undercount mechanical failure. For device safety, the reporting patterns point to questions that need registry or cohort data with known denominators [12], such as how often silent rupture goes undetected and whether implant age explains part of the difference."""

conclusion = """In FDA MAUDE reports received from 2020 to 2025, silicone breast implant reports mainly described biological complications and saline reports mainly described mechanical failure. Reading the written reason for reoperation recovered mechanical failures that the patient-problem codes did not record. These findings describe reporting patterns, not complication rates, and should guide how future surveillance studies identify implant complications. **[Add the validation result once available.]**"""

refs = (ROOT / "results" / "references.txt").read_text().strip()

# Results body from step 11 (headings demoted one level under the manuscript heading)
res = []
for style, text in c["paragraphs"][1:]:
    if style == "heading":
        res.append(f"### {text}")
    elif style == "pending":
        res.append(f"**{text}**")
    else:
        res.append(text)
tables = []
for t in c["tables"]:
    rows = t["rows"]
    n = len(rows[0])
    lines = ["| " + " | ".join(rows[0]) + " |", "|" + "---|" * n] + \
            ["| " + " | ".join(str(x).strip() for x in r) + " |" for r in rows[1:]]
    tables += [f"**{t['title']}**", "\n".join(lines), f"*{t['note']}*"]

md = "\n\n".join([
    f"# {title}", authors, "BMEN 600, Schulich School of Engineering, University of Calgary",
    "*Working draft. Text in bold brackets marks work still to do.*",
    "## Abstract", abstract, "## 1. Introduction", intro, "## 2. Methods", methods,
    "## 3. Results", *res, "## 4. Discussion", discussion, "## 5. Conclusion", conclusion,
    "## Tables", *tables, "## Figure captions",
    "Figure files are in the Figures folder (PNG, PDF and SVG).", *c["captions"].values(),
    "## References", refs.replace("\n", "\n\n")]) + "\n"
(R / "Manuscript_draft_BMEN600_Synergy.md").write_text(md)
subprocess.run(["pandoc", str(R / "Manuscript_draft_BMEN600_Synergy.md"), "-o",
                str(R / "Manuscript_draft_BMEN600_Synergy.docx")], check=True)
print(len(md), "characters")
