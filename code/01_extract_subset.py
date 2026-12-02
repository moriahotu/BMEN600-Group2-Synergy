"""
Step 1: Extract the FTR/FWM breast implant subset from the FDA MDR data files.

The FDA zip files are read as streams (they are not unzipped to disk). The
device files for 2020 to 2025 define the set of breast implant reports: any
report with a device record whose product code is FTR (silicone gel-filled)
or FWM (saline-filled). Every other FDA table is then filtered to those
report keys. All columns are kept as text so identifiers and codes keep
their exact form.

This step extends the extraction script used for the 2020 to 2025 device
extraction (extract_breast_implants.py) to the remaining FDA tables. Parsing
rules are unchanged: files are read as Latin-1, a physical line with too few
'|' separators is joined to the next line (a line break inside free text),
and extra '|' characters are kept inside the last (free-text) column.

Input:  data/fda_source/*.zip  (see README for the exact FDA file names)
Output: data/raw/*.csv and quality_assurance/extraction_log.json

Usage:  python code/01_extract_subset.py
"""

import csv
import hashlib
import io
import json
import sys
import time
import zipfile

from config import FDA, RAW, QA, YEARS, PRODUCT_CODES, DEVICE_FILE

RAW.mkdir(parents=True, exist_ok=True)
log = {"run_started": time.strftime("%Y-%m-%d %H:%M:%S"), "files": {}, "outputs": {}}
csv.field_size_limit(sys.maxsize)


def find(pattern):
    hits = sorted(FDA.glob(pattern))
    if not hits:
        raise FileNotFoundError(f"No FDA file matching {pattern} in {FDA}")
    return hits[-1]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def rows(path, fixed_header=None, member_hint=None):
    """Yield (header, fields) for every record in the text file inside an FDA zip."""
    z = zipfile.ZipFile(path)
    members = [i for i in z.infolist() if not i.is_dir()]
    if member_hint:
        members = [m for m in members if member_hint.lower() in m.filename.lower()] or members
    member = members[0]
    stats = log["files"].setdefault(path.name, {
        "sha256": sha256(path), "bytes_zip": path.stat().st_size,
        "member": member.filename, "bytes_uncompressed": member.file_size,
        "rows_read": 0, "rows_repaired": 0, "rows_with_extra_separators": 0})
    with z.open(member) as raw:
        text = io.TextIOWrapper(raw, encoding="latin-1", newline="")
        if fixed_header:
            header = fixed_header
        else:
            header = text.readline().rstrip("\r\n").lstrip("﻿\xef\xbb\xbf").split("|")
            header = [h.strip() for h in header]
        n = len(header)
        pending = None
        for line in text:
            line = line.rstrip("\r\n")
            if pending is not None:
                line = pending + " " + line
                pending = None
            parts = line.split("|")
            if len(parts) < n:
                pending = line
                stats["rows_repaired"] += 1
                continue
            if len(parts) > n:
                parts = parts[: n - 1] + ["|".join(parts[n - 1:])]
                stats["rows_with_extra_separators"] += 1
            stats["rows_read"] += 1
            yield header, parts


def write(name, header, records):
    with open(RAW / name, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(records)
    log["outputs"][name] = len(records)
    print(f"  wrote {name}: {len(records):,} rows", flush=True)


# ---------------- 1. Device records with product code FTR or FWM ----------------
dev_records, dev_header, keys = [], None, set()
for y in YEARS:
    path = find(f"device{y}.zip")
    for header, p in rows(path):
        if dev_header is None:
            dev_header = header + ["SOURCE_FILE"]
            i_code = header.index("DEVICE_REPORT_PRODUCT_CODE")
            i_key = header.index("MDR_REPORT_KEY")
        if header != dev_header[:-1]:
            raise ValueError(f"{path.name} header differs from the first device file")
        if p[i_code].strip() in PRODUCT_CODES:
            dev_records.append(p + [path.name])
            keys.add(p[i_key].strip())
    print(f"{path.name}: cumulative {len(dev_records):,} breast implant device rows", flush=True)
write(DEVICE_FILE, dev_header, dev_records)
log["unique_report_keys_from_devices"] = len(keys)


def filter_file(path, out_name, key_col="MDR_REPORT_KEY", fixed_header=None):
    recs, hdr = [], None
    for header, p in rows(path, fixed_header=fixed_header):
        if hdr is None:
            hdr = header
            i = header.index(key_col)
        if p[i].strip() in keys:
            recs.append(p)
    write(out_name, hdr, recs)


def copy_dictionary(path, out_name):
    """Problem-code dictionaries are small: copy every row."""
    z = zipfile.ZipFile(path) if path.suffix == ".zip" else None
    if z:
        member = [i for i in z.infolist() if not i.is_dir()][0]
        blob = z.read(member)
    else:
        blob = path.read_bytes()
    try:
        data = blob.decode("utf-8-sig")
    except UnicodeDecodeError:
        data = blob.decode("latin-1")
    (RAW / out_name).write_text(data, encoding="utf-8")
    log["files"][path.name] = {"sha256": sha256(path), "copied_to": out_name}
    print(f"  copied {out_name}", flush=True)


# ---------------- 2. Other FDA tables, filtered to those report keys ----------------
filter_file(find("mdrfoithru*.zip"), "breast_implant_master.csv")
filter_file(find("patientthru*.zip"), "breast_implant_patients.csv")
filter_file(find("patientproblemcode_thru*.zip"), "breast_implant_patient_problem_codes.csv")
devprob = find("foidevproblem_thru*.zip")
first = next(rows(devprob))[0]
log["files"].pop(devprob.name, None)   # discard counts from the header peek
if "MDR_REPORT_KEY" in first:
    filter_file(devprob, "breast_implant_device_problem_codes.csv")
else:
    # Some releases of this file have no header row.
    filter_file(devprob, "breast_implant_device_problem_codes.csv",
                fixed_header=["MDR_REPORT_KEY", "DEVICE_PROBLEM_CODE"])
for y in YEARS:
    filter_file(find(f"foitext{y}.zip"), f"breast_implant_narratives_{y}.csv")

copy_dictionary(find("patientproblemcodes20*.zip"), "patient_problem_code_dictionary.csv")
copy_dictionary(find("deviceproblemcodes20*.zip"), "device_problem_code_dictionary.csv")

log["run_finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
with open(QA / "extraction_log.json", "w") as fh:
    json.dump(log, fh, indent=2)
print("Extraction log: quality_assurance/extraction_log.json")
