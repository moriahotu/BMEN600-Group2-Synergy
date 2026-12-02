"""
Step 8: Inter-rater agreement and classification performance for the manual
validation sample. Run only after both reviewers have submitted their worksheets.

Inputs (manual_validation/)
  completed/Reviewer_Worksheet_Asma.xlsx       original, unchanged labels of reviewer 1
  completed/Reviewer_Worksheet_Nazanin.xlsx    original, unchanged labels of reviewer 2
  completed/consensus_labels.csv               agreed labels after discussion and adjudication
  automated_classification_key.csv             machine labels (written by step 7)

Outputs (results/validation/)
  interrater_agreement.csv     kappa (95% CI) and percentage agreement per label
  classification_performance.csv
        sensitivity, specificity, PPV and NPV for every automated method and label,
        under three treatments of "Unclear" consensus labels (excluded, counted as
        Yes, counted as No). Reported (1) separately for each implant group, with
        95% Wilson intervals, and (2) for both groups combined, weighted to the
        2020 to 2025 group sizes, with 95% stratified bootstrap intervals.

The sample is stratified (100 silicone and 100 saline reports) although
silicone reports are 71% of the comparison set. An unweighted pooled estimate
would over-represent saline reports, so it is not reported. Each report in
group g carries the weight N_g / n_g (comparison-set size divided by sample
size). Agreement statistics describe the sample itself and are given for the
whole sample and for each group.
  validation_input_checks.txt  completeness checks on the worksheets

Usage:
  python code/08_validation_analysis.py
  python code/08_validation_analysis.py --test   (runs on simulated labels to check the code;
                                                 writes nothing to results/)
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from config import ROOT, VALIDATION
from stats_utils import cohen_kappa, wilson

LABELS = ["RUPTURE", "DEFLATION", "LEAK", "CAPSULAR_CONTRACTURE", "INFECTION", "PAIN",
          "OTHER_LOCAL_BIOLOGICAL", "SYSTEMIC_SYMPTOMS"]
SUMMARIES = {"MECHANICAL": ["RUPTURE", "DEFLATION", "LEAK"],
             "BIOLOGICAL": ["CAPSULAR_CONTRACTURE", "INFECTION", "PAIN", "OTHER_LOCAL_BIOLOGICAL"]}
VALID = {"Yes", "No", "Unclear"}
COMPLETED = VALIDATION / "completed"
OUT = ROOT / "results" / "validation"


def tidy(df):
    df = df.copy()
    for c in LABELS:
        df[c] = df[c].fillna("").astype(str).str.strip().str.capitalize().replace({"Nan": "", "Y": "Yes", "N": "No",
                                                                         "U": "Unclear"})
    return df


def add_summaries(df):
    for name, parts in SUMMARIES.items():
        yes = (df[parts] == "Yes").any(axis=1)
        unclear = (df[parts] == "Unclear").any(axis=1)
        df[name] = np.where(yes, "Yes", np.where(unclear, "Unclear", "No"))
    return df


def check(df, who, lines):
    bad = []
    for c in LABELS:
        invalid = ~df[c].isin(VALID)
        if invalid.any():
            bad.append(f"{who}: {int(invalid.sum())} blank or invalid values in {c} "
                       f"(rows {', '.join(df.loc[invalid, 'REVIEW_ID'].head(10))})")
    if df["REVIEW_ID"].duplicated().any():
        bad.append(f"{who}: repeated REVIEW_ID values")
    lines += bad or [f"{who}: all {len(df)} rows complete"]
    return not bad


def agreement(r1, r2, key):
    rows = []
    m0 = r1.merge(r2, on="REVIEW_ID", suffixes=("_1", "_2")).merge(key[["REVIEW_ID", "IMPLANT_TYPE"]], on="REVIEW_ID")
    for grp in ["Whole sample (100 per group)", "Silicone", "Saline"]:
        m = m0 if grp.startswith("Whole") else m0[m0["IMPLANT_TYPE"] == grp]
        rows += _agree_rows(m, grp)
    return pd.DataFrame(rows)


def _agree_rows(m, grp):
    rows = []
    for lab in LABELS + list(SUMMARIES):
        ok = m[f"{lab}_1"].isin(VALID) & m[f"{lab}_2"].isin(VALID)   # a blank label is left out
        a, b = m.loc[ok, f"{lab}_1"], m.loc[ok, f"{lab}_2"]
        k3, po3, lo3, hi3 = cohen_kappa(a, b)
        # Binary version: Yes versus not Yes
        k2, po2, lo2, hi2 = cohen_kappa((a == "Yes").astype(int), (b == "Yes").astype(int))
        rows.append({"Group": grp, "Label": lab, "Reports": int(ok.sum()),
                     "Yes (reviewer 1)": int((a == "Yes").sum()), "Yes (reviewer 2)": int((b == "Yes").sum()),
                     "Unclear (reviewer 1)": int((a == "Unclear").sum()),
                     "Unclear (reviewer 2)": int((b == "Unclear").sum()),
                     "Agreement % (3 categories)": round(100 * po3, 1),
                     "Kappa (3 categories)": round(k3, 3), "Kappa 95% CI low": round(lo3, 3),
                     "Kappa 95% CI high": round(hi3, 3),
                     "Agreement % (Yes vs not Yes)": round(100 * po2, 1),
                     "Kappa (Yes vs not Yes)": round(k2, 3), "Kappa binary 95% CI low": round(lo2, 3),
                     "Kappa binary 95% CI high": round(hi2, 3)})
    return rows


def perf(ref, pred):
    tp = int(((ref == 1) & (pred == 1)).sum()); fn = int(((ref == 1) & (pred == 0)).sum())
    fp = int(((ref == 0) & (pred == 1)).sum()); tn = int(((ref == 0) & (pred == 0)).sum())
    out = {"TP": tp, "FN": fn, "FP": fp, "TN": tn}
    for name, k, n in [("Sensitivity", tp, tp + fn), ("Specificity", tn, tn + fp),
                       ("PPV", tp, tp + fp), ("NPV", tn, tn + fn)]:
        lo, hi = wilson(k, n)
        out[name] = round(100 * k / n, 1) if n else np.nan
        out[f"{name} 95% CI"] = f"{100 * lo:.1f} to {100 * hi:.1f}" if n else "n/a"
    return out


def reference(d, lab, treat):
    if treat == "Unclear excluded":
        d = d[d[lab] != "Unclear"]
        return d, (d[lab] == "Yes").astype(int)
    if treat == "Unclear as Yes":
        return d, d[lab].isin(["Yes", "Unclear"]).astype(int)
    return d, (d[lab] == "Yes").astype(int)


def weighted_metrics(ref, pred, w):
    ref, pred, w = np.asarray(ref), np.asarray(pred), np.asarray(w, dtype=float)
    tp = w[(ref == 1) & (pred == 1)].sum(); fn = w[(ref == 1) & (pred == 0)].sum()
    fp = w[(ref == 0) & (pred == 1)].sum(); tn = w[(ref == 0) & (pred == 0)].sum()
    safe = lambda a, b: 100 * a / b if b > 0 else np.nan
    return {"Sensitivity": safe(tp, tp + fn), "Specificity": safe(tn, tn + fp),
            "PPV": safe(tp, tp + fp), "NPV": safe(tn, tn + fn)}


def performance(cons, key, frame_size, n_boot=2000, seed=600):
    m = cons.merge(key, on="REVIEW_ID")
    n_sample = m["IMPLANT_TYPE"].value_counts()
    weight = m["IMPLANT_TYPE"].map(lambda g: frame_size[g] / n_sample[g])
    m = m.assign(_w=weight)
    methods = sorted({c.split("__")[1] for c in key.columns if c.startswith("AUTO__")})
    rng = np.random.default_rng(seed)
    groups = m["IMPLANT_TYPE"].values
    # Stratified bootstrap: B x n matrix of row positions, resampled within each group.
    boot = np.hstack([rng.choice(np.flatnonzero(groups == g), size=(n_boot, int(n_sample[g])), replace=True)
                      for g in n_sample.index])
    w_all = m["_w"].values
    rows = []
    for lab in LABELS + list(SUMMARIES):
        for method in methods:
            col = f"AUTO__{method}__{lab}"
            if col not in m:
                continue
            pred_all = m[col].astype(int).values
            for treat in ["Unclear excluded", "Unclear as Yes", "Unclear as No"]:
                for grp in ["Silicone", "Saline"]:
                    d, ref = reference(m[m["IMPLANT_TYPE"] == grp], lab, treat)
                    rows.append({"Label": lab, "Method": method, "Unclear handling": treat,
                                 "Implant group": grp, "Reports": len(d),
                                 **perf(ref, d[col].astype(int))})
                # Both groups, weighted to the comparison-set sizes
                lab_vals = m[lab].values
                keep = (lab_vals != "Unclear") if treat == "Unclear excluded" else np.ones(len(m), bool)
                ref_all = (np.isin(lab_vals, ["Yes", "Unclear"]) if treat == "Unclear as Yes"
                           else (lab_vals == "Yes")).astype(int)
                est = weighted_metrics(ref_all[keep], pred_all[keep], w_all[keep])
                R, P, W, K = ref_all[boot], pred_all[boot], w_all[boot] * keep[boot], keep
                cells = {"tp": (R == 1) & (P == 1), "fn": (R == 1) & (P == 0),
                         "fp": (R == 0) & (P == 1), "tn": (R == 0) & (P == 0)}
                sums = {k: (W * v).sum(axis=1) for k, v in cells.items()}
                with np.errstate(invalid="ignore", divide="ignore"):
                    bt = {"Sensitivity": 100 * sums["tp"] / (sums["tp"] + sums["fn"]),
                          "Specificity": 100 * sums["tn"] / (sums["tn"] + sums["fp"]),
                          "PPV": 100 * sums["tp"] / (sums["tp"] + sums["fp"]),
                          "NPV": 100 * sums["tn"] / (sums["tn"] + sums["fn"])}
                row = {"Label": lab, "Method": method, "Unclear handling": treat,
                       "Implant group": "Both, weighted to 2020-2025 group sizes", "Reports": int(keep.sum())}
                for k, v in est.items():
                    row[k] = round(v, 1) if not np.isnan(v) else np.nan
                    q = bt[k][~np.isnan(bt[k])]
                    row[f"{k} 95% CI"] = (f"{np.quantile(q, .025):.1f} to {np.quantile(q, .975):.1f} (bootstrap)"
                                          if len(q) > 0.9 * n_boot else "n/a")
                rows.append(row)
    return pd.DataFrame(rows)


def read_sheet(path):
    """Read a reviewer worksheet saved as .xlsx or .csv. Column names are matched
    without regard to case or spaces. The sheet with the most review rows (R001 to
    R200) is used, so the practice tabs are skipped."""
    if path.suffix.lower() == ".csv":
        frames = [pd.read_csv(path, dtype=str)]
    else:
        frames = list(pd.read_excel(path, sheet_name=None, dtype=str).values())
    best = None
    for df in frames:
        df.columns = [str(c).strip().upper().replace(" ", "_") for c in df.columns]
        if "REVIEW_ID" in df.columns and all(l in df.columns for l in LABELS):
            df = df[df["REVIEW_ID"].astype(str).str.strip().str.match(r"^R\d{3}$")].copy()
            if best is None or len(df) > len(best):
                best = df
    if best is None or best.empty:
        raise ValueError(f"{path.name}: no sheet with REVIEW_ID R001 to R200 and all eight label columns")
    best["REVIEW_ID"] = best["REVIEW_ID"].str.strip()
    return tidy(best)


def find_file(word):
    hits = sorted(p for p in COMPLETED.glob("*") if word.lower() in p.name.lower()
                  and p.suffix.lower() in (".xlsx", ".csv"))
    return hits[0] if hits else None


def simulate(key, seed=1):
    """Simulated reviewer labels used only to test this script."""
    rng = np.random.default_rng(seed)
    base = pd.DataFrame({"REVIEW_ID": key["REVIEW_ID"]})
    for lab in LABELS:
        auto = key.get(f"AUTO__COMBINED__{lab}", pd.Series(0, index=key.index)).astype(int).values
        truth = np.where(rng.random(len(key)) < 0.9, auto, 1 - auto)
        base[lab] = np.where(truth == 1, "Yes", "No")
    r1, r2 = base.copy(), base.copy()
    for r in (r1, r2):
        for lab in LABELS:
            flip = rng.random(len(r)) < 0.08
            r.loc[flip, lab] = rng.choice(["Yes", "No", "Unclear"], flip.sum())
    return r1, r2, base


def main(test=False):
    key = pd.read_csv(VALIDATION / "automated_classification_key.csv", dtype=str)
    lines = []
    if test:
        r1, r2, cons = simulate(key)
        cons = add_summaries(cons)
        out = Path(ROOT / "quality_assurance" / "validation_code_test_SIMULATED")
    else:
        f1, f2, fc = find_file("asma"), find_file("nazanin"), find_file("consensus")
        if f1 is None or f2 is None:
            print("Validation not run. Put both worksheets in manual_validation/completed "
                  "(file names containing Asma and Nazanin).")
            return
        r1, r2 = read_sheet(f1), read_sheet(f2)
        cons = read_sheet(fc) if fc is not None else None
        out = OUT
    out.mkdir(parents=True, exist_ok=True)
    ok = check(r1, "Reviewer 1", lines) & check(r2, "Reviewer 2", lines)
    if set(r1["REVIEW_ID"]) != set(key["REVIEW_ID"]) or set(r2["REVIEW_ID"]) != set(key["REVIEW_ID"]):
        lines.append("Worksheet REVIEW_ID values do not match the sample")
        ok = False
    if test:
        (out / "README.txt").write_text("SIMULATED LABELS. These files test the analysis code only. "
                                        "They are not validation results.\n")
    (out / "validation_input_checks.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    if not ok:
        print("Fix the worksheets before analysis.")
        return
    r1, r2 = add_summaries(r1), add_summaries(r2)
    ag = agreement(r1, r2, key)
    ag.to_csv(out / "interrater_agreement.csv", index=False)
    print(ag.to_string(index=False))
    fm = None if test else find_file("moriah")
    if fm is not None:
        # Secondary, not pre-specified: the adjudicator also labelled all 200 reports,
        # so her labels give a third independent reading of each report.
        r3 = add_summaries(read_sheet(fm))
        extra = pd.concat([agreement(r1, r3, key).assign(Pair="Asma vs Moriah"),
                           agreement(r2, r3, key).assign(Pair="Nazanin vs Moriah")])
        extra.to_csv(out / "interrater_agreement_with_adjudicator.csv", index=False)
    if cons is None:
        print("consensus_labels.csv not found: performance metrics not calculated yet.")
        return
    if not check(cons, "Consensus", lines):
        print("Consensus file incomplete.")
        return
    cons = add_summaries(cons)
    frame = json.loads((VALIDATION / "sampling_record.json").read_text())["frame_size"]
    pf = performance(cons, key, frame)
    pf.to_csv(out / "classification_performance.csv", index=False)
    if fm is not None:
        # Secondary, not pre-specified: the same accuracy measures with the adjudicator's
        # own labels for all 200 reports as the reference. A blank label counts as Unclear.
        r3 = read_sheet(fm)
        for lab in LABELS:
            r3[lab] = r3[lab].where(r3[lab].isin(VALID), "Unclear")
        alt = performance(add_summaries(r3), key, frame)
        alt.to_csv(out / "classification_performance_adjudicator_reference.csv", index=False)
    print(pf[(pf["Unclear handling"] == "Unclear excluded")
             & pf["Implant group"].str.startswith("Both")].to_string(index=False))

    # Description of the mechanical complications the main method missed (not a test)
    mm = cons.merge(key, on="REVIEW_ID")
    miss = mm[(mm["MECHANICAL"] == "Yes") & (mm["AUTO__COMBINED__MECHANICAL"].astype(int) == 0)].copy()
    txt = miss["REASON_TEXT"].fillna("").str.strip()
    no_reason = txt.str.contains(r"NOT UNDERGONE|NO INFORMATION|^N/A|SUBMITTING THIS REPORT", regex=True)
    miss["Reason statement"] = np.where(txt.eq(""), "No reason statement",
                                        np.where(no_reason, "Statement gives no reason",
                                                 "Statement names another problem only"))
    miss[["REVIEW_ID", "IMPLANT_TYPE", "MFR_GROUP", "Reason statement"]].to_csv(
        out / "mechanical_missed_by_main_method.csv", index=False)

    # Pre-specified extras (validation_extras.py, rules fixed on 27 November 2026)
    import validation_extras as vx
    rules = vx.load_rules(VALIDATION / "prespecified_rules.json")
    m = cons.merge(key, on="REVIEW_ID")
    tests = vx.paired_method_tests(m)
    tests.to_csv(out / "paired_method_tests.csv", index=False)
    verdict, numbers = vx.decision(pf, tests, rules)
    verdict.to_csv(out / "prespecified_decision.csv", index=False)
    print(verdict.to_string(index=False))
    t2 = pd.read_csv(ROOT / "results" / "tables" / "T2_primary_mechanical_biological.csv")
    observed = {}
    for lab, measure in (("MECHANICAL", "Any mechanical complication"), ("BIOLOGICAL", "Any biological complication")):
        r = t2[t2["Measure"] == measure].iloc[0]
        observed[("Silicone", lab)] = r["Silicone n"] / r["Silicone N"]
        observed[("Saline", lab)] = r["Saline n"] / r["Saline N"]
    corr = vx.corrected_shares(m, observed)
    corr.to_csv(out / "misclassification_corrected_shares.csv", index=False)
    print(corr.to_string(index=False))


if __name__ == "__main__":
    main(test="--test" in sys.argv)
