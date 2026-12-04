# BMEN 600 Group 2 Synergy: silicone and saline breast implant reports in FDA MAUDE, 2020 to 2025

**Team.** Neriah Otu, Ukeme Inyang, Nazanin Askari, Asma Sadia Khan (University of Calgary)

**Research question.** How do reported mechanical and biological complications differ between silicone-filled and saline-filled breast implants, and can standardized text-based classification improve the identification of these complications in FDA MAUDE?

MAUDE holds submitted adverse event reports, not a record of everyone who received an implant. Every percentage here is a share of reports. None is an incidence, a complication rate or a comparative risk.

## Dataset and how to get it

* **Source.** U.S. Food and Drug Administration, MDR data files (the downloadable form of MAUDE): https://www.fda.gov/medical-devices/medical-device-reporting-mdr-how-report-medical-device-problems/mdr-data-files
* **Accessed.** 11 November 2026 (12 November 2026, 01:46 UTC). The 18 file names and their SHA-256 checksums are in `data/fda_source/SHA256SUMS.txt`.
* **Inclusion.** Reports whose device record carries product code FTR (silicone gel) or FWM (saline), received from 1 January 2020 to 31 December 2025.
* **Independent case.** One report (MDR report key). One patient can file more than one report, for example one per breast. Sensitivity analyses S3 and S3b count probable pairs once.
* **Final sample.** 237,135 reports (169,205 silicone and 67,930 saline).

The FDA files are public, but they are not stored in this repository because of their size (about 4 GB). `code/00_download_fda_files.sh` downloads them and checks the checksums. The reviewer worksheets from the manual validation are also not included, because they hold report-level narrative text.

## Setup

* Python 3.13 (tested with 3.13.18 on Linux). Install the packages with `pip install -r requirements.txt`.
* Optional: Node.js 22 and `npm install docx`, only for the Word version of the Results (step 12).
* A full run needs about 8 GB of memory. Steps 2 to 11 take about 6 minutes, and extraction from the FDA files adds about 10 minutes.

## How to run

```
bash code/00_download_fda_files.sh      # downloads the FDA files into data/fda_source and checks checksums
python run_all.py --extract             # extracts the breast implant subset, then runs every analysis step
```

After the first extraction, `python run_all.py` starts from `data/raw/`. Random steps use fixed seeds (600), so a rerun gives the same numbers. The validation steps (15, 8, 14 and 16) run only when the completed reviewer worksheets are in `manual_validation/completed/`.

## What each script does

| Step | Script | What it does |
|---|---|---|
| 0 | `00_download_fda_files.sh` | Downloads the FDA files and records SHA-256 checksums |
| 1 | `01_extract_subset.py` | Reads the zipped FDA files as streams and keeps records linked to FTR or FWM devices |
| 2 | `02_build_analysis_dataset.py` | Checks every table, links them into one row per report, applies the inclusion rules and logs each exclusion |
| 3 | `03_classify.py` | Applies the main (combined) classification and six comparison methods |
| 4 | `04_statistics.py` | Shares with Wilson intervals, silicone minus saline differences, trends, manufacturer analyses |
| 5 | `05_sensitivity.py` | Twelve sensitivity analyses, including probable paired reports |
| 6 | `06_figures.py` | Figures from the result tables |
| 7 | `07_validation_sample.py` | Draws the 200-report validation sample (seed 600) and builds blinded worksheets |
| 8 | `08_validation_analysis.py` | Kappa, sensitivity, specificity and predictive values, weighted estimates with a stratified bootstrap |
| 9 | `09_data_dictionary.py` | Data dictionary |
| 10 | `10_verify.py` | Recomputes the main counts and statistics with independent code |
| 11 | `11_write_results.py` | Writes the Results text and records where every number comes from |
| 12 | `12_build_results_docx.js` | Word version of the Results (optional) |
| 13 | `13_write_manuscript.py` | Earlier draft of the manuscript text |
| 14 | `14_validation_figures.py` | Validation figure |
| 15 | `15_build_consensus.py` | Forms the reference standard from the three reviewers' worksheets |
| 16 | `16_verify_validation.py` | Rechecks the validation results with independent code |
| 17 | `17_report_structure.py` | Counts codes and labels per report (Table 1 rows) |
| | `config.py`, `stats_utils.py`, `validation_extras.py`, `manufacturers.py` | Shared settings, statistics functions, McNemar and Rogan-Gladen functions, manufacturer grouping |

## Where the paper's tables and figures come from

| In the paper | Script | File |
|---|---|---|
| Figure 1, report selection | 06 | `figures/Figure1_report_selection_flow.png` |
| Table 1, dataset characteristics | 04, 17 | `results/tables/T1_dataset_characteristics.csv`, `T1b_codes_and_labels_per_report.csv` |
| Figure 2 and Table 2, silicone and saline comparison | 06, 04 | `figures/Figure2_mechanical_biological_by_group.png`, `results/tables/T2_primary_mechanical_biological.csv`, `T3_detailed_categories.csv` |
| Table 3 and Figure 3, accuracy against manual review (primary result) | 08, 14 | `results/validation/classification_performance.csv`, `figures/Figure8_validation.png` |
| Pre-specified decision rule and McNemar tests | 08 | `manual_validation/prespecified_rules.json`, `results/validation/prespecified_decision.csv`, `paired_method_tests.csv` |
| Misclassification-corrected shares | 08 | `results/validation/misclassification_corrected_shares.csv` |
| Table S2 and Figure S4, sensitivity analyses | 05, 06 | `results/tables/T7_sensitivity_analyses.csv`, `figures/Figure7_sensitivity_analyses.png` |
| Figure S1, specific labels | 06 | `figures/Figure4_specific_complications.png` |
| Figure S2, annual trends | 06 | `figures/Figure3_annual_trends.png` |
| Figure S3, manufacturers | 06 | `figures/Figure6_manufacturer_groups.png` |
| Figure S5, information sources | 06 | `figures/Figure5_identification_methods.png` |

## Folders

| Folder | Contents |
|---|---|
| `code/` | Numbered analysis scripts |
| `results/tables/` | Result tables (CSV, plus one Excel workbook) |
| `results/validation/` | Agreement, accuracy, decision rule and corrected shares |
| `figures/` | Figures as PNG and PDF |
| `manual_validation/` | Reviewer guide, sampling record and the pre-specified decision rule |
| `quality_assurance/` | Cleaning log, extraction log and verification results |
| `data/fda_source/` | Checksums of the FDA files (the files themselves are downloaded by step 0) |
| `docs/` | Supplementary Tables S1 to S4 and Figures S1 to S5 cited in the paper |
| `midterm/` | Midterm pipeline (2024 and 2025) and the Nov 6 multi-label classification step, kept for the record |

## Project history

### Candidate Project 1: Endometriosis Fibrosis and Macrophage–Fibroblast Signalling


We want to investigate which macrophage–fibroblast signalling pathways are reproducibly dysregulated across independent human single-cell endometriosis datasets.

#### Datasets

GSE213216: https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE213216

GSE179640: https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE179640

#### Biggest Uncertainty

Our biggest uncertainty is whether comparable macrophage and fibroblast populations are represented across both datasets well enough to independently validate the same signalling pathways.

### Candidate Project 2: Breast Implants and MAUDE Data Quality

#### Possible Research Question

We want to investigate whether missing patient demographic information in FDA MAUDE breast implant adverse-event reports differs systematically by event type, manufacturer, and reporting source.

#### Datasets

FDA MAUDE Database: https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfmaude/textsearch.cfm

openFDA Device Event API: https://open.fda.gov/apis/device/event/

#### Biggest Uncertainty

Our biggest uncertainty is whether demographic fields are captured consistently enough across reporting pathways and years to distinguish meaningful missingness patterns from changes in MAUDE reporting practices.

### Current decision 

We are currently leaning toward the endometriosis study because, based on our preliminary research, the datasets appear more accessible and easier to navigate.


### Project Decision (Oct 2)

**REVISE.** The overall project works, but we need to change our research question.

We have moved from the endometriosis study to Candidate Project 2, breast implant adverse-event reports in the FDA MAUDE database. The topic and data source are settled. The research question is not final yet. We will inspect the data first (available fields, missing values, duplicate reports, and what counts as one independent case) and then choose one focused question the data can support before the Midterm Research Plan on Oct 16.

### Team Plan (Oct 2)

Every task has leads and reviewers, and each member leads some tasks and reviews others. This is a draft that we will adjust once the research question is final.

| Task | Lead(s) | Collaborators and Reviewers | What does the whole team need to understand? |
|---|---|---|---|
| Literature Review and Background Research | Ukeme, Neriah | Asma and Nazanin add and check sources in their areas | What is known about breast implant adverse events and what is unresolved |
| Dataset Interpretation | Nazanin | Ukeme | What one MAUDE report represents and why report counts are not incidence |
| Dataset Cleaning and Preprocessing | Nazanin, Asma | Neriah | Inclusion criteria, duplicate reports, and how missing values are handled |
| Analysis | Ukeme, Nazanin | Asma | What each analysis step does and why we chose it |
| Validation and Evaluation | Asma | Neriah and Ukeme independently check the outputs | How we confirm the results are not misleading |
| Interpretation | Neriah, Ukeme | Nazanin, Asma | The biological and clinical meaning of the results and the limits of surveillance data |
| Documentation and Reproducibility | Asma, Neriah | Nazanin | How to get from the raw FDA data to our figures using this repository |

### 9 October 2026 — Preliminary analysis

- Created an initial comparison of the top 10 coded problems in silicone-only and saline-only breast implant reports received by FDA MAUDE in 2025.
- Uploaded the plotting script, comparison table, and graph in PNG and PDF formats.
- Selected the top 10 problems across both implant groups combined. Percentages use reports with at least one nonblank problem code within each group.
- Excluded information-status codes from the ranking and reports involving both implant types from the comparison.

**Interpretation:** Results describe submitted reports, not complication risks among implant recipients. Each report can include multiple problems.

**Next steps:** Review the graph and data quality, examine related literature, and refine the final research question.

### 15 October 2026 — Reproducible pipeline

- Added numbered scripts that run from the repository folder on any computer.
- Step 1 rebuilds the report-level table from the separate FDA extract files and matches the 9 October merged file exactly (40,245 reports: 31,387 silicone, 8,858 saline).
- Added 95% confidence intervals to the problem-code comparison.
- Added the narrative "reason for reoperation" extraction and a validation sample.

### 15 October 2026 — Study period and midterm outputs

- Study period set to reports received from 2020 to 2025. Preliminary results now cover 2024 and 2025 (79,982 reports: 61,673 silicone, 18,309 saline).
- Study years moved into `midterm/scripts/config.py`.
- Added the year-by-year comparison (Table 5).

The graded version is commit [6bf884c](https://github.com/moriahotu/BMEN600-Group2-Synergy/commit/6bf884c394f3e160372cc60f8a04497a3029a74c).
