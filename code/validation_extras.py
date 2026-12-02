"""
Extra validation analyses, written and fixed on 27 November 2026, before any
reviewer label was seen. Called by 08_validation_analysis.py.

1. Paired comparison of identification methods (exact McNemar test).
   On the same reports, does one method find more confirmed complications
   (sensitivity) or raise more false alarms (specificity) than another?

2. Pre-specified decision rule for the research question
   (rules stored in manual_validation/prespecified_rules.json).

3. Correction of the main silicone and saline shares for misclassification
   (Rogan and Gladen, 1978), using the sensitivity and specificity of the main
   method measured in each implant group.
"""

import json

import numpy as np
import pandas as pd
from scipy.stats import binom, binomtest

PAIRS = [("CODE", "COMBINED"), ("CODE", "REASON"), ("REASON", "COMBINED"),
         ("COMBINED", "DEVCODE"), ("COMBINED", "ANYTEXT"), ("COMBINED", "REASON_EXPANDED"),
         ("COMBINED", "EXTENDED")]
KEY_LABELS = ["MECHANICAL", "BIOLOGICAL", "RUPTURE", "DEFLATION", "CAPSULAR_CONTRACTURE"]


def exact_mcnemar(b, c):
    """Two-sided exact McNemar p value from the two discordant counts."""
    n = b + c
    return 1.0 if n == 0 else binomtest(b, n, 0.5).pvalue


def midp_mcnemar(b, c):
    """Two-sided mid-p McNemar value (Fagerland, Lydersen and Laake, 2013): twice the
    one-sided exact tail probability minus the point probability of the observed split.
    Added on 27 November 2026 after the labels arrived, as a companion to the
    pre-specified exact test; the decision rule still uses the exact test."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return float(min(1.0, 2 * binom.cdf(k, n, 0.5) - binom.pmf(k, n, 0.5)))


def paired_method_tests(m, groups=("Silicone", "Saline", "Both")):
    """m: consensus labels merged with the automated key (Unclear rows removed per label)."""
    rows = []
    for lab in KEY_LABELS:
        for a, b in PAIRS:
            ca, cb = f"AUTO__{a}__{lab}", f"AUTO__{b}__{lab}"
            if ca not in m or cb not in m:
                continue
            for grp in groups:
                d = m if grp == "Both" else m[m["IMPLANT_TYPE"] == grp]
                d = d[d[lab] != "Unclear"]
                ref = (d[lab] == "Yes").values
                pa, pb = d[ca].astype(int).values == 1, d[cb].astype(int).values == 1
                for what, mask in (("Sensitivity (reference Yes)", ref), ("Specificity (reference No)", ~ref)):
                    if what.startswith("Sensitivity"):
                        only_a, only_b = int((pa & ~pb & mask).sum()), int((pb & ~pa & mask).sum())
                        ka, kb = int((pa & mask).sum()), int((pb & mask).sum())
                    else:   # correct negatives
                        only_a, only_b = int((~pa & pb & mask).sum()), int((~pb & pa & mask).sum())
                        ka, kb = int((~pa & mask).sum()), int((~pb & mask).sum())
                    n = int(mask.sum())
                    rows.append({"Label": lab, "Measure": what, "Implant group": grp, "Reports": n,
                                 "Method A": a, "Method B": b,
                                 "A correct": ka, "B correct": kb,
                                 "A %": round(100 * ka / n, 1) if n else np.nan,
                                 "B %": round(100 * kb / n, 1) if n else np.nan,
                                 "Only A correct": only_a, "Only B correct": only_b,
                                 "Exact McNemar p": round(exact_mcnemar(only_a, only_b), 4),
                                 "Mid-p McNemar p": round(midp_mcnemar(only_a, only_b), 4)})
    return pd.DataFrame(rows)


def decision(perf, tests, rules):
    """Apply the pre-specified rule to the weighted (both groups) results."""
    r = rules["text_improves_identification"]
    lab, new, old = r["label"], r["new_method"], r["old_method"]
    both = perf[(perf["Implant group"].str.startswith("Both")) & (perf["Unclear handling"] == "Unclear excluded")
                & (perf["Label"] == lab)].set_index("Method")
    t = tests[(tests["Label"] == lab) & (tests["Implant group"] == "Both")
              & (tests["Measure"].str.startswith("Sensitivity")) & (tests["Method A"] == old)
              & (tests["Method B"] == new)]
    p = float(t["Exact McNemar p"].iloc[0]) if len(t) else np.nan
    sens_new, sens_old = both.loc[new, "Sensitivity"], both.loc[old, "Sensitivity"]
    ppv_new = both.loc[new, "PPV"]
    ppv_old = both.loc[old, "PPV"] if not pd.isna(both.loc[old, "PPV"]) else np.nan
    drop = (ppv_old - ppv_new) if not pd.isna(ppv_old) else 0.0
    checks = {
        "Sensitivity higher than the old method": bool(sens_new > sens_old),
        f"Exact McNemar p < {r['alpha']}": bool(p < r["alpha"]),
        f"PPV of the new method at least {r['min_ppv']}%": bool(ppv_new >= r["min_ppv"]),
        f"PPV drop no more than {r['max_ppv_drop']} points": bool(drop <= r["max_ppv_drop"]),
    }
    return pd.DataFrame([{"Rule": k, "Met": v} for k, v in checks.items()] +
                        [{"Rule": "Text-based identification counts as an improvement", "Met": all(checks.values())}]), \
        {"sens_new": sens_new, "sens_old": sens_old, "ppv_new": ppv_new, "ppv_old": ppv_old, "p": p}


def rogan_gladen(p_obs, sens, spec):
    denom = sens + spec - 1
    if denom <= 0:
        return np.nan
    return float(np.clip((p_obs + spec - 1) / denom, 0, 1))


def corrected_shares(m, observed, n_boot=2000, seed=600, method="COMBINED"):
    """observed: {(group, label): observed share in the full comparison set}.
    Sensitivity and specificity are estimated within each group from the validation
    sample (Unclear excluded) and resampled with a within-group bootstrap."""
    rng = np.random.default_rng(seed)
    rows = []
    for lab in ("MECHANICAL", "BIOLOGICAL"):
        col = f"AUTO__{method}__{lab}"
        est, boots = {}, {}
        for grp in ("Silicone", "Saline"):
            d = m[(m["IMPLANT_TYPE"] == grp) & (m[lab] != "Unclear")]
            ref, pred = (d[lab] == "Yes").values, d[col].astype(int).values == 1

            def ss(idx):
                r, p = ref[idx], pred[idx]
                se = (r & p).sum() / max(r.sum(), 1)
                sp = (~r & ~p).sum() / max((~r).sum(), 1)
                return se, sp
            se, sp = ss(np.arange(len(d)))
            est[grp] = (se, sp, rogan_gladen(observed[(grp, lab)], se, sp))
            boots[grp] = np.array([rogan_gladen(observed[(grp, lab)], *ss(rng.integers(0, len(d), len(d))))
                                   for _ in range(n_boot)])
        for grp in ("Silicone", "Saline"):
            se, sp, pc = est[grp]
            b = boots[grp][~np.isnan(boots[grp])]
            rows.append({"Label": lab, "Group": grp, "Observed %": round(100 * observed[(grp, lab)], 1),
                         "Sensitivity %": round(100 * se, 1), "Specificity %": round(100 * sp, 1),
                         "Corrected %": round(100 * pc, 1) if not np.isnan(pc) else np.nan,
                         "Corrected 95% CI": f"{100 * np.quantile(b, .025):.1f} to {100 * np.quantile(b, .975):.1f}"
                         if len(b) > 0.9 * n_boot else "n/a"})
        diff = boots["Silicone"] - boots["Saline"]
        diff = diff[~np.isnan(diff)]
        dc = est["Silicone"][2] - est["Saline"][2]
        rows.append({"Label": lab, "Group": "Silicone minus saline",
                     "Observed %": round(100 * (observed[("Silicone", lab)] - observed[("Saline", lab)]), 1),
                     "Corrected %": round(100 * dc, 1) if not np.isnan(dc) else np.nan,
                     "Corrected 95% CI": f"{100 * np.quantile(diff, .025):.1f} to {100 * np.quantile(diff, .975):.1f}"
                     if len(diff) > 0.9 * n_boot else "n/a"})
    return pd.DataFrame(rows)


def load_rules(path):
    return json.loads(path.read_text())
