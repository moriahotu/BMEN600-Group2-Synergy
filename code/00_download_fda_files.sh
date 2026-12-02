#!/usr/bin/env bash
# Download the FDA MDR (MAUDE) data files used by this study into data/fda_source/.
# Source page: https://www.fda.gov/medical-devices/medical-device-reporting-mdr-how-report-medical-device-problems/mdr-data-files
# The FDA server rejects requests without a browser-like user agent.
set -euo pipefail
cd "$(dirname "$0")/../data/fda_source"
BASE=https://www.accessdata.fda.gov/MAUDE/ftparea
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
FILES="patientproblemcodes2026.zip deviceproblemcodes2025.zip
device2020.zip device2021.zip device2022.zip device2023.zip device2024.zip device2025.zip
mdrfoithru2025.zip patientthru2025.zip patientproblemcode_thru2025.zip foidevproblem_thru2025.zip
foitext2020.zip foitext2021.zip foitext2022.zip foitext2023.zip foitext2024.zip foitext2025.zip"
for f in $FILES; do
  if [ -s "$f" ] && unzip -tq "$f" >/dev/null 2>&1; then echo "have $f"; continue; fi
  curl -sSL --retry 5 --retry-delay 10 -A "$UA" -H "Referer: https://www.fda.gov/" -o "$f" "$BASE/$f"
  unzip -tq "$f" >/dev/null && echo "ok $f $(stat -c %s "$f")" || { echo "BAD $f"; exit 1; }
done
date -u +"Downloaded %Y-%m-%dT%H:%M:%SZ" > DOWNLOAD_DATE.txt
sha256sum *.zip > SHA256SUMS.txt
