"""Run the SQL analyses on Olist data with DuckDB, then chart and model the results.

Outputs:
  reports/tables/*.csv       one CSV per SQL query
  reports/figures/*.png      charts used in the README
  reports/ecommerce_results.json  headline numbers
"""
from pathlib import Path
import json

import duckdb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

ROOT = Path(__file__).resolve().parents[1]
SQL = ROOT / "sql"
TABLES = ROOT / "reports" / "tables"
FIGS = ROOT / "reports" / "figures"
BLUE, GREY, RED = "#1F4E79", "#9AA5B1", "#C0392B"


def run_sql(con: duckdb.DuckDBPyConnection) -> dict[str, pd.DataFrame]:
    con.execute((SQL / "00_views.sql").read_text())
    out = {}
    for f in sorted(SQL.glob("0[1-9]_*.sql")):
        df = con.execute(f.read_text()).df()
        df.to_csv(TABLES / f"{f.stem}.csv", index=False)
        out[f.stem] = df
        print(f"ran {f.name}: {len(df)} rows")
    return out


def late_delivery_model(con: duckdb.DuckDBPyConnection) -> dict:
    """Logistic regression: does late delivery raise the odds of a 1-2 star review
    after controlling for order value, freight share, item count, state, and month?"""
    df = con.execute("""
        SELECT CASE WHEN review_score <= 2 THEN 1 ELSE 0 END AS bad_review,
               CASE WHEN order_delivered_customer_date > order_estimated_delivery_date THEN 1 ELSE 0 END AS late,
               DATE_DIFF('day', order_purchase_timestamp, order_delivered_customer_date) AS delivery_days,
               LN(item_value + 1) AS log_value,
               freight_value / NULLIF(item_value + freight_value, 0) AS freight_share,
               n_items,
               customer_state,
               STRFTIME(order_purchase_timestamp, '%Y-%m') AS month
        FROM order_facts
        WHERE order_status = 'delivered' AND order_delivered_customer_date IS NOT NULL
          AND review_score IS NOT NULL AND item_value IS NOT NULL
    """).df().dropna()
    m = smf.logit("bad_review ~ late + log_value + freight_share + n_items + C(customer_state) + C(month)",
                  data=df).fit(disp=False)
    ci = np.exp(m.conf_int().loc["late"])
    # Average marginal effect of being late, in percentage points
    p_late = m.predict(df.assign(late=1)).mean()
    p_ontime = m.predict(df.assign(late=0)).mean()
    return {
        "n_orders": int(len(df)),
        "late_rate_pct": round(100 * df["late"].mean(), 1),
        "odds_ratio_late": round(float(np.exp(m.params["late"])), 2),
        "odds_ratio_95ci": [round(float(ci[0]), 2), round(float(ci[1]), 2)],
        "p_value": float(m.pvalues["late"]),
        "pred_bad_review_if_late_pct": round(100 * p_late, 1),
        "pred_bad_review_if_on_time_pct": round(100 * p_ontime, 1),
    }


def charts(t: dict[str, pd.DataFrame]) -> None:
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})

    # 1. Monthly GMV and orders
    k = t["01_monthly_kpis"]
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.bar(k["month"], k["gmv_brl"] / 1e6, width=20, color=BLUE)
    ax.set_ylabel("GMV (R$ millions)")
    ax.set_title("Monthly GMV grew ~8.6x from Jan 2017 to the Nov 2017 Black Friday peak")
    fig.tight_layout(); fig.savefig(FIGS / "monthly_gmv.png", dpi=150); plt.close(fig)

    # 2. Funnel
    f = t["02_order_funnel"]
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.barh(f["stage"][::-1], f["pct_of_placed"][::-1], color=[GREY] * (len(f) - 1) + [BLUE])
    for y, (v, n) in enumerate(zip(f["pct_of_placed"][::-1], f["orders"][::-1])):
        ax.text(v + 1, y, f"{v:.1f}%  ({n:,})", va="center")
    ax.set_xlim(0, 115); ax.set_xlabel("% of placed orders")
    ax.set_title("Order funnel: where placed orders drop off")
    fig.tight_layout(); fig.savefig(FIGS / "order_funnel.png", dpi=150); plt.close(fig)

    # 3. Retention curve (average across cohorts with >= 6 months of follow-up)
    c = t["03_cohort_retention"]
    c = c[c["cohort_month"] <= "2018-02-01"]
    curve = (c[c["month_number"].between(1, 6)]
             .groupby("month_number")
             .apply(lambda g: 100 * g["active_customers"].sum() / g["new_customers"].sum()))
    fig, ax = plt.subplots(figsize=(7, 3.6))
    ax.plot(curve.index, curve.values, marker="o", color=BLUE)
    for x, y in curve.items():
        ax.annotate(f"{y:.2f}%", (x, y), textcoords="offset points", xytext=(0, 7), ha="center")
    ax.set_xlabel("Months after first purchase"); ax.set_ylabel("% of cohort buying again")
    ax.set_ylim(0, max(curve.values) * 1.5)
    ax.set_title("Repeat purchase is rare: under 1% buy again in any later month")
    fig.tight_layout(); fig.savefig(FIGS / "retention_curve.png", dpi=150); plt.close(fig)

    # 4. Delivery vs reviews
    d = t["04_delivery_vs_reviews"]
    labels = d["delivery_bucket"].str[3:]
    colors = [BLUE if "early" in s or "promised" in s else RED for s in labels]
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(labels, d["pct_1_2_star"], color=colors)
    for x, v in enumerate(d["pct_1_2_star"]):
        ax.text(x, v + 1, f"{v:.0f}%", ha="center")
    ax.set_ylabel("% of reviews that are 1-2 stars")
    ax.set_title("Late deliveries drive bad reviews")
    plt.setp(ax.get_xticklabels(), rotation=15, ha="right")
    fig.tight_layout(); fig.savefig(FIGS / "delivery_vs_reviews.png", dpi=150); plt.close(fig)


def main() -> None:
    TABLES.mkdir(parents=True, exist_ok=True); FIGS.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    import os; os.chdir(ROOT)
    t = run_sql(con)
    model = late_delivery_model(con)
    charts(t)

    k, f, d, r = t["01_monthly_kpis"], t["02_order_funnel"], t["04_delivery_vs_reviews"], t["06_rfm_segments"]
    c = t["03_cohort_retention"]
    any_repeat = con.execute("""
        SELECT ROUND(100.0 * AVG(CASE WHEN n >= 2 THEN 1 ELSE 0 END), 2)
        FROM (SELECT customer_unique_id, COUNT(DISTINCT order_id) n FROM order_facts
              WHERE order_status NOT IN ('canceled','unavailable') GROUP BY 1)
    """).fetchone()[0]
    results = {
        "orders_in_window": int(f.loc[f.stage == "Placed", "orders"].iloc[0]),
        "gmv_total_brl": int(k["gmv_brl"].sum()),
        "gmv_jan_2017_brl": int(k["gmv_brl"].iloc[0]),
        "gmv_peak_month": str(k.loc[k["gmv_brl"].idxmax(), "month"])[:7],
        "gmv_peak_brl": int(k["gmv_brl"].max()),
        "aov_brl": round(float((k["gmv_brl"].sum() / k["orders"].sum())), 2),
        "funnel": f[["stage", "orders", "pct_of_placed"]].to_dict("records"),
        "pct_customers_ever_repeat": float(any_repeat),
        "delivery_vs_reviews": d.to_dict("records"),
        "late_delivery_model": model,
        "rfm_segments": r.to_dict("records"),
    }
    (ROOT / "reports" / "ecommerce_results.json").write_text(json.dumps(results, indent=2, default=str))
    print(json.dumps({k_: v for k_, v in results.items() if k_ not in ("funnel", "delivery_vs_reviews", "rfm_segments")}, indent=2, default=str))


if __name__ == "__main__":
    main()
