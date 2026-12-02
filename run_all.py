"""Run the full analysis in order.

Usage
  python run_all.py              steps 2 to 7, 9 to 11 and 17 (uses the extracted subset in data/raw)
  python run_all.py --extract    also step 1 (needs the FDA zip files in data/fda_source)

The validation steps (15, 8, 14 and 16) run automatically when the completed reviewer
worksheets are in manual_validation/completed. The worksheets are not in the public repository.
Step 12 (Word version of the Results) runs only if Node.js and the npm package docx are installed.
"""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def run(script):
    print(f"\n===== {script} =====", flush=True)
    subprocess.run([sys.executable, str(ROOT / "code" / script)], check=True, cwd=ROOT)


steps = (["01_extract_subset.py"] if "--extract" in sys.argv else []) + [
    "02_build_analysis_dataset.py", "03_classify.py", "04_statistics.py", "17_report_structure.py",
    "05_sensitivity.py", "06_figures.py", "07_validation_sample.py", "09_data_dictionary.py",
    "11_write_results.py", "10_verify.py"]
for s in steps:
    run(s)

completed = ROOT / "manual_validation" / "completed"
if completed.exists() and any(completed.glob("*Asma*.xlsx")) and any(completed.glob("*Nazanin*.xlsx")):
    for s in ["15_build_consensus.py", "08_validation_analysis.py", "14_validation_figures.py",
              "16_verify_validation.py"]:
        run(s)
else:
    print("\nValidation steps skipped: reviewer worksheets not found in manual_validation/completed.")

if shutil.which("node"):
    print("\n===== 12_build_results_docx.js =====", flush=True)
    subprocess.run(["node", str(ROOT / "code" / "12_build_results_docx.js")], check=True, cwd=ROOT)
else:
    print("\nStep 12 skipped: Node.js not found.")
print("\nDone.")
