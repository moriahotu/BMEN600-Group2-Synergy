"""Settings shared by every analysis script."""

from pathlib import Path

YEARS = ["2020", "2021", "2022", "2023", "2024", "2025"]
LABEL = f"{YEARS[0]}-{YEARS[-1]}"
GROUPS = ["Silicone", "Saline"]
PRODUCT_CODES = {"FTR": "Silicone", "FWM": "Saline"}

ROOT = Path(__file__).resolve().parent.parent
FDA = ROOT / "data" / "fda_source"          # original FDA zip files (not modified)
RAW = ROOT / "data" / "raw"                 # FTR/FWM subset extracted from the FDA zips
PROCESSED = ROOT / "data" / "processed"     # analysis-ready and classified datasets
TABLES = ROOT / "results" / "tables"
FIGURES = ROOT / "figures"
FIGDATA = ROOT / "figures" / "figure_data"
VALIDATION = ROOT / "manual_validation"
QA = ROOT / "quality_assurance"

for p in (PROCESSED, TABLES, FIGURES, FIGDATA, VALIDATION, QA):
    p.mkdir(parents=True, exist_ok=True)

# Extracted subset files (written by 01_extract_subset.py).
DEVICE_FILE = "breast_implant_devices_2020_2025.csv"
MASTER_FILE = "breast_implant_master.csv"
PATIENT_FILE = "breast_implant_patients.csv"
PROBLEM_FILE = "breast_implant_patient_problem_codes.csv"
DEVPROBLEM_FILE = "breast_implant_device_problem_codes.csv"
NARRATIVE_FILES = [f"breast_implant_narratives_{y}.csv" for y in YEARS]

# Patient-problem codes that describe report completeness, not a clinical problem.
INFORMATION_STATUS_CODES = {"4580", "4581", "4582"}

# Random seed fixed in the approved validation plan (repository step 3).
VALIDATION_SEED = 600
VALIDATION_PER_GROUP = 100
