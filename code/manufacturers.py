"""Harmonize free-text manufacturer names into manufacturer groups.

MAUDE stores manufacturer names as free text, so the same company appears
under many spellings (for example "ALLERGAN (COSTA RICA)", "ALLERGEN",
"MCGHAN / ALLERGAN"). Each name is matched against the ordered rules below.
The first matching rule wins. When the name gives no match, the street
address is used, because each major manufacturing site has a fixed address.
Names that match no rule and have no recognized address are labelled
"Other" if a name is present and "Not reported" if the name is blank or
states that the manufacturer is unknown.

Company histories used for grouping (product lines that changed owner are
kept together so that a manufacturer group follows one product line):
  Allergan: includes McGhan, Inamed, Natrelle and AbbVie names, and the
            Costa Rica, Arklow and Santa Barbara sites.
  Mentor:   includes Johnson & Johnson, Dow Corning, Heyer-Schulte and
            Clovermed names for Mentor products.
  Sientra / Tiger Aesthetics: includes Silimed (former Sientra supplier) and
            Tiger Aesthetics Medical (acquired the Sientra breast line).
  Establishment Labs: includes Motiva.
  Ideal Implant: includes Bimini Health Tech.
"""

import re

RULES = [
    ("Not reported", r"^\s*$|^(UNK|UNKNOWN|UKNOWN|UNKOWN|UNK MANUFACTURER|UNKNOWN MANUFACTU?R?E?R?|MANUFACTURER UNKNOWN|UNKNOWN MANUFACTUER)\s*$"),
    ("Establishment Labs", r"ESTABLISHMENT LABS|MOTIVA|COYOL"),
    ("Sientra / Tiger Aesthetics", r"SIENTRA|SIENTA|SIENTREA|TIGER AESTHETICS|SILIMED"),
    ("Ideal Implant", r"IDEAL IMPLANT|BIMINI"),
    ("Mentor", r"MENTOR|MENTRO|JOHNSON\s*(&|AND)\s*JOHNSON|J\s*&\s*J|DOW CORNING|HEYER|CLOVERMED"),
    ("Allergan", r"ALLERG|ALLEGRAN|ALLEGAN|ALLERAN|ALLKERGAN|LLERGAN|MCGHAN|MC GHAN|MEGHAN|MOGHAN|MCGANN|INAMED|NATRELLE|NUTRELLE|ABBVIE|ARKLOW|COSTA RICA|SANTA BARBARA|ZONA FRANCA|900 PARKWAY"),
]
ADDRESS_RULES = [
    ("Allergan", r"900 PARKWAY GLOBAL PARK|ZONA FRANCA|LA AURORA DE HEREDIA"),
    ("Mentor", r"3041 SKYWAY CIRCLE"),
    ("Establishment Labs", r"COYOL"),
]
UNKNOWN_NAMES = re.compile(r"^(UNK|UNKNOWN)")


def harmonize(name: str, address: str = "") -> str:
    """Return the manufacturer group for one free-text name and address."""
    n = (name or "").upper().strip()
    a = (address or "").upper().strip()
    if n.startswith("NON-ALLERGAN"):
        return "Other"
    for group, pattern in RULES:
        if group == "Not reported":
            continue
        if re.search(pattern, n):
            return group
    for group, pattern in ADDRESS_RULES:
        if re.search(pattern, a):
            return group
    if re.search(RULES[0][1], n) or UNKNOWN_NAMES.match(n):
        return "Not reported"
    return "Other"
