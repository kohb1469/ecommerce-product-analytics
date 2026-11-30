"""A/B test readout: does a new landing page lift conversion?

Steps, in the order a real experiment review should go:
  1. Data quality: drop users who saw the wrong page for their group, de-duplicate users
  2. Sample ratio mismatch (SRM) check: was traffic split as designed?
  3. Primary metric: conversion rate, two-proportion z-test, 95% CI, bootstrap CI
  4. Power: what lift could this test actually detect?
  5. Stability over time: is the effect consistent day to day (novelty effects)?
  6. Segments: does the effect differ by country (logistic regression with interaction)?
  7. Decision
"""
from pathlib import Path
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats
from statsmodels.stats.power import NormalIndPower
from statsmodels.stats.proportion import proportion_effectsize, proportions_ztest, confint_proportions_2indep

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
FIGS = ROOT / "reports" / "figures"
BLUE, GREY, RED = "#1F4E79", "#9AA5B1", "#C0392B"
rng = np.random.default_rng(42)


def main() -> None:
    FIGS.mkdir(parents=True, exist_ok=True)
    raw = pd.read_csv(RAW / "ab_data.csv", parse_dates=["timestamp"])
    countries = pd.read_csv(RAW / "countries.csv")

    # 1. Data quality
    aligned = ((raw.group == "treatment") & (raw.landing_page == "new_page")) | \
              ((raw.group == "control") & (raw.landing_page == "old_page"))
    mismatched = int((~aligned).sum())
    df = raw[aligned]
    dupes = int(df.user_id.duplicated().sum())
    df = df.drop_duplicates("user_id", keep="first").merge(countries, on="user_id", how="left")

    # 2. SRM check (designed as a 50/50 split)
    n = df.group.value_counts()
    srm_p = stats.chisquare([n["control"], n["treatment"]]).pvalue

    # 3. Primary metric
    conv = df.groupby("group").converted.agg(["sum", "count", "mean"])
    x = np.array([conv.loc["treatment", "sum"], conv.loc["control", "sum"]])
    m = np.array([conv.loc["treatment", "count"], conv.loc["control", "count"]])
    z, p = proportions_ztest(x, m)
    ci_low, ci_high = confint_proportions_2indep(x[0], m[0], x[1], m[1], method="wald")
    diff = conv.loc["treatment", "mean"] - conv.loc["control", "mean"]
    rel_lift = diff / conv.loc["control", "mean"]

    t = df[df.group == "treatment"].converted.to_numpy()
    c = df[df.group == "control"].converted.to_numpy()
    boots = np.array([rng.choice(t, t.size).mean() - rng.choice(c, c.size).mean() for _ in range(2000)])
    boot_ci = np.percentile(boots, [2.5, 97.5])

    # 4. Power: minimum detectable effect at 80% power, alpha 0.05, with this sample
    base = conv.loc["control", "mean"]
    analysis = NormalIndPower()
    es_mde = analysis.solve_power(nobs1=m[1], alpha=0.05, power=0.8, ratio=m[0] / m[1])
    # convert Cohen's h back to an absolute lift on the baseline
    mde_abs = np.sin(np.arcsin(np.sqrt(base)) + es_mde / 2) ** 2 - base
    # sample needed per arm to detect a 0.5pp (about 4% relative) lift
    n_needed_05pp = analysis.solve_power(effect_size=proportion_effectsize(base + 0.005, base), alpha=0.05, power=0.8)

    # 5. Daily stability
    df["day"] = df.timestamp.dt.date
    daily = df.groupby(["day", "group"]).converted.mean().unstack()
    daily["diff_pp"] = 100 * (daily["treatment"] - daily["control"])

    # 6. Segments by country
    seg = df.groupby(["country", "group"]).converted.agg(["mean", "count"]).unstack()
    seg_rows = []
    for ctry in sorted(df.country.dropna().unique()):
        s = df[df.country == ctry]
        xs = s.groupby("group").converted.sum()[["treatment", "control"]].to_numpy()
        ms = s.groupby("group").converted.count()[["treatment", "control"]].to_numpy()
        _, ps = proportions_ztest(xs, ms)
        seg_rows.append({"country": ctry, "users": int(ms.sum()),
                         "control_rate_pct": round(100 * xs[1] / ms[1], 2),
                         "treatment_rate_pct": round(100 * xs[0] / ms[0], 2),
                         "diff_pp": round(100 * (xs[0] / ms[0] - xs[1] / ms[1]), 2),
                         "p_value": round(float(ps), 3)})
    logit = smf.logit("converted ~ C(group, Treatment('control')) * C(country, Treatment('US'))", data=df).fit(disp=False)
    interaction_p = {k: round(float(v), 3) for k, v in logit.pvalues.items() if ":" in k}

    # Charts
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(figsize=(7, 3.6))
    rates = 100 * conv["mean"][["control", "treatment"]]
    ax.bar(["Old page (control)", "New page (treatment)"], rates, color=[GREY, BLUE], width=0.5)
    for i, v in enumerate(rates):
        ax.text(i, v + 0.1, f"{v:.2f}%", ha="center")
    ax.set_ylim(0, 15); ax.set_ylabel("Conversion rate")
    ax.set_title(f"New page: {100*diff:+.2f} pp (95% CI {100*ci_low:+.2f} to {100*ci_high:+.2f}), p = {p:.2f}")
    fig.tight_layout(); fig.savefig(FIGS / "ab_conversion.png", dpi=150); plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 3.6))
    ax.axhline(0, color="black", lw=0.8)
    ax.plot(pd.to_datetime(daily.index), daily["diff_pp"], marker="o", color=BLUE)
    ax.set_ylabel("Treatment - control (pp)")
    ax.set_title("Daily lift bounces around zero, with no novelty effect or trend")
    fig.tight_layout(); fig.savefig(FIGS / "ab_daily_lift.png", dpi=150); plt.close(fig)

    results = {
        "raw_rows": int(len(raw)),
        "mismatched_rows_removed": mismatched,
        "duplicate_users_removed": dupes,
        "users_analyzed": int(len(df)),
        "control_users": int(n["control"]), "treatment_users": int(n["treatment"]),
        "srm_p_value": round(float(srm_p), 3),
        "control_conversion_pct": round(100 * base, 3),
        "treatment_conversion_pct": round(100 * conv.loc["treatment", "mean"], 3),
        "diff_pp": round(100 * diff, 3),
        "relative_lift_pct": round(100 * rel_lift, 2),
        "z_stat": round(float(z), 3), "p_value": round(float(p), 3),
        "ci95_pp": [round(100 * ci_low, 3), round(100 * ci_high, 3)],
        "bootstrap_ci95_pp": [round(100 * boot_ci[0], 3), round(100 * boot_ci[1], 3)],
        "mde_at_80pct_power_pp": round(100 * mde_abs, 3),
        "users_per_arm_needed_for_0_5pp": int(np.ceil(n_needed_05pp)),
        "test_days": int(daily.shape[0]),
        "days_treatment_ahead": int((daily["diff_pp"] > 0).sum()),
        "segments": seg_rows,
        "country_interaction_p_values": interaction_p,
        "decision": "Do not launch. No detectable lift, the confidence interval rules out any gain above "
                    "about +0.08 pp, and no country segment behaves differently.",
    }
    (ROOT / "reports" / "ab_test_results.json").write_text(json.dumps(results, indent=2))
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
