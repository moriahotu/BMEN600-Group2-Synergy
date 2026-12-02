"""Statistical helpers used by the analysis, verification and validation scripts.

All intervals are two-sided 95% intervals.
"""

import math

import numpy as np
from scipy import stats

Z = stats.norm.ppf(0.975)


def wilson(k, n, z=Z):
    """Wilson score interval for a single proportion k/n (Wilson, 1927)."""
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    denom = 1 + z ** 2 / n
    centre = (p + z ** 2 / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z ** 2 / (4 * n ** 2)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def newcombe(k1, n1, k2, n2, z=Z):
    """Newcombe hybrid score interval (method 10) for p1 - p2 (Newcombe, 1998)."""
    p1, p2 = k1 / n1, k2 / n2
    l1, u1 = wilson(k1, n1, z)
    l2, u2 = wilson(k2, n2, z)
    d = p1 - p2
    lower = d - math.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2)
    upper = d + math.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2)
    return d, lower, upper


def proportion_ratio(k1, n1, k2, n2, z=Z):
    """Ratio of two reporting proportions with a log-scale Wald interval.

    Returns NaN when either count is zero. This is a ratio of shares of reports,
    not a relative risk among implant recipients.
    """
    if k1 == 0 or k2 == 0:
        return (np.nan, np.nan, np.nan)
    r = (k1 / n1) / (k2 / n2)
    se = math.sqrt(1 / k1 - 1 / n1 + 1 / k2 - 1 / n2)
    return r, math.exp(math.log(r) - z * se), math.exp(math.log(r) + z * se)


def chi2_2x2(k1, n1, k2, n2):
    """Pearson chi-square test (no continuity correction) for a 2 x 2 table.

    Returns (statistic, p value, minimum expected count). Callers report the
    minimum expected count so the large-sample assumption can be checked;
    Fisher's exact test is used instead when any expected count is below 5.
    """
    table = np.array([[k1, n1 - k1], [k2, n2 - k2]])
    if table.sum(axis=0).min() == 0:
        return (np.nan, np.nan, 0.0, "not testable")
    chi2, p, _, expected = stats.chi2_contingency(table, correction=False)
    if expected.min() < 5:
        _, p = stats.fisher_exact(table)
        return (np.nan, p, float(expected.min()), "Fisher exact")
    return (chi2, p, float(expected.min()), "Pearson chi-square")


def holm(pvalues):
    """Holm step-down adjusted p values (family-wise error control)."""
    p = np.asarray(pvalues, dtype=float)
    out = np.full_like(p, np.nan)
    ok = ~np.isnan(p)
    idx = np.argsort(p[ok])
    m = ok.sum()
    adj = np.empty(m)
    running = 0.0
    for rank, i in enumerate(idx):
        running = max(running, (m - rank) * p[ok][i])
        adj[i] = min(1.0, running)
    out[ok] = adj
    return out


def cohens_h(p1, p2):
    """Cohen's h effect size for two proportions."""
    return 2 * math.asin(math.sqrt(p1)) - 2 * math.asin(math.sqrt(p2))


def cohen_kappa(a, b):
    """Cohen's kappa for two binary or categorical label vectors, with a
    large-sample 95% interval (Fleiss, Cohen and Everitt 1969 variance)."""
    a = np.asarray(a)
    b = np.asarray(b)
    cats = sorted(set(a) | set(b))
    n = len(a)
    if n == 0:
        return (np.nan, np.nan, np.nan, np.nan)
    m = np.array([[np.sum((a == i) & (b == j)) for j in cats] for i in cats]) / n
    po = np.trace(m)
    r, c = m.sum(axis=1), m.sum(axis=0)
    pe = float(np.sum(r * c))
    if pe == 1:
        return (np.nan, po, np.nan, np.nan)
    k = (po - pe) / (1 - pe)
    # Asymptotic standard error (Fleiss et al., 1969)
    term1 = sum(m[i, i] * (1 - (r[i] + c[i]) * (1 - k)) ** 2 for i in range(len(cats)))
    term2 = (1 - k) ** 2 * sum(m[i, j] * (c[i] + r[j]) ** 2
                               for i in range(len(cats)) for j in range(len(cats)) if i != j)
    term3 = (k - pe * (1 - k)) ** 2
    var = max(term1 + term2 - term3, 0) / (n * (1 - pe) ** 2)
    se = math.sqrt(var)
    return (k, po, k - Z * se, k + Z * se)


def fmt_pct(k, n, digits=1):
    return f"{k:,} ({100 * k / n:.{digits}f}%)" if n else "n/a"
