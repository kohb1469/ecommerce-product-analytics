# E-commerce Product Analytics: Funnels, Retention, Customer Experience, and an A/B Test

End-to-end product analytics on **real e-commerce data**: SQL (DuckDB) for funnels, cohorts, and segmentation, a regression model that isolates what drives bad reviews, and a full A/B test readout with a launch decision.

| Dataset | What it is | Size |
|---|---|---|
| [Olist Brazilian E-Commerce](https://github.com/olist/work-at-olist-data) | Real orders from the Olist marketplace, Jan 2017 to Aug 2018 | 99,092 orders, 8 tables |
| Landing page A/B test (Udacity) | Real experiment: old vs new landing page, 23 days | 294,478 users |

## Key findings

1. **Late delivery is the #1 driver of bad reviews.** 8% of orders arrive after the promised date. Late orders get a 1-2 star review **52%** of the time vs **9%** for on-time orders, holding order value, freight share, item count, state, and month constant (logistic regression, odds ratio **11.4**, 95% CI 10.8 to 12.1).
2. **Almost nobody comes back.** Only **3.0%** of customers ever place a second order, and under 1% of any monthly cohort buys again in any single later month.
3. **High spenders are slipping away.** "At-risk high spenders" (one order, last bought ~1 year ago) are 23% of customers but **37% of revenue**, the biggest win-back opportunity.
4. **The fulfillment funnel is healthy until the review.** 97% of placed orders are delivered, but only 76% end in a 4-5 star review. The experience gap, not logistics capacity, is where value leaks.
5. **A/B test: do not launch the new landing page.** Conversion went from 12.04% to 11.88% (**-0.16 pp, p = 0.19**). The 95% CI (-0.39 to +0.08 pp) rules out any meaningful gain, and no country segment behaves differently.

## 1. SQL analysis (DuckDB)

All business logic lives in plain SQL in [`sql/`](sql/), so it runs the same on Snowflake or BigQuery with minimal changes.

| File | Question it answers | Techniques |
|---|---|---|
| `00_views.sql` | Clean, one-row-per-order fact table | CTEs, joins, `ROW_NUMBER()` de-duplication |
| `01_monthly_kpis.sql` | How did GMV, orders, AOV trend? | aggregation, `DATE_TRUNC` |
| `02_order_funnel.sql` | Where do orders drop off? | conditional aggregation, `FIRST_VALUE`/`LAG` window functions |
| `03_cohort_retention.sql` | Do customers come back? | cohort analysis, `DATE_DIFF`, self-joins |
| `04_delivery_vs_reviews.sql` | Does delivery timing affect reviews? | bucketing with `CASE`, rates |
| `05_category_performance.sql` | Which categories earn the most and review best? | multi-table joins, `HAVING` |
| `06_rfm_segments.sql` | Who are our valuable customers? | RFM scoring with `NTILE`, segment rules |

### Monthly GMV
R$15.7M GMV over 20 months. GMV grew **8.6x** from Jan 2017 (R$137K) to the Nov 2017 Black Friday peak (R$1.17M), then plateaued around R$1.0-1.15M per month. Average order value: **R$160**.

![Monthly GMV](reports/figures/monthly_gmv.png)

### Order funnel

| Stage | Orders | % of placed |
|---|---|---|
| Placed | 99,092 | 100.0% |
| Payment approved | 98,957 | 99.9% |
| Shipped | 97,376 | 98.3% |
| Delivered | 96,203 | 97.1% |
| Reviewed | 95,568 | 96.4% |
| Reviewed 4-5 stars | 75,466 | 76.2% |

![Order funnel](reports/figures/order_funnel.png)

### Retention
![Retention curve](reports/figures/retention_curve.png)

### Delivery timing vs reviews

| Delivery vs promised date | Orders | Avg review | 1-2 star | 5 star |
|---|---|---|---|---|
| 10+ days early | 61,270 | 4.32 | 8.9% | 64.0% |
| 1-9 days early | 26,632 | 4.23 | 9.9% | 59.0% |
| On the promised day | 1,280 | 4.04 | 12.3% | 50.6% |
| 1-3 days late | 1,851 | 3.29 | 32.2% | 33.2% |
| 4-7 days late | 1,748 | 2.11 | 67.6% | 14.1% |
| 8+ days late | 2,779 | 1.70 | 79.2% | 7.1% |

![Delivery vs reviews](reports/figures/delivery_vs_reviews.png)

**Is it really the delivery?** Late orders could differ in other ways (bigger orders, remote states, peak season). A logistic regression on 95,560 delivered orders controls for order value, freight share, item count, customer state, and purchase month. Being late still multiplies the odds of a 1-2 star review by **11.4x**. That works out to **51.8% vs 9.3%** predicted bad-review rates.

### RFM segments

| Segment | % customers | % revenue | Avg spend (R$) |
|---|---|---|---|
| Recent high spenders | 24.1% | 38.1% | 262 |
| At-risk high spenders | 23.3% | 37.3% | 265 |
| Dormant one-time buyers | 25.4% | 9.8% | 64 |
| Recent one-time buyers | 24.3% | 9.2% | 63 |
| Loyal repeat buyers | 1.7% | 3.2% | 314 |
| Lapsed repeat buyers | 1.4% | 2.5% | 302 |

## 2. A/B test readout: new landing page

A proper experiment review, in order:

| Step | Result |
|---|---|
| **Data quality** | Removed 3,893 rows (1.3%) where users saw the wrong page for their group, and 1 duplicate user. 290,584 users analyzed. |
| **Sample ratio mismatch** | 145,274 control vs 145,310 treatment, chi-square p = 0.95, so the 50/50 split worked |
| **Primary metric** | Control 12.04%, treatment 11.88%, **-0.16 pp** (-1.3% relative), z = -1.31, **p = 0.19** |
| **Confidence interval** | 95% CI -0.39 to +0.08 pp (bootstrap: -0.39 to +0.09 pp) |
| **Power** | With 145K users per arm, the minimum detectable effect at 80% power is 0.34 pp. Detecting a 0.5 pp lift would need only ~68K per arm, so the test was well powered. |
| **Stability over time** | Treatment was ahead on only 7 of 23 days, with no novelty spike or trend |
| **Segments** | US -0.22 pp, UK +0.11 pp, CA -0.69 pp, none significant. Country x treatment interactions p = 0.24 (UK) and 0.38 (CA). |
| **Decision** | **Do not launch.** The best case (+0.08 pp) isn't worth the change, and the point estimate is negative. |

![A/B conversion](reports/figures/ab_conversion.png)
![Daily lift](reports/figures/ab_daily_lift.png)

## Recommendations

1. **Set honest delivery promises and fix late lanes first.** Orders delivered on the promised day already score worse than early ones, and every day late compounds the damage. Pad estimates on chronically late routes and prioritize carriers by on-time rate.
2. **Build a second-purchase program.** With 97% one-time buyers, even moving repeat rate from 3% to 5% is worth more than most acquisition tweaks. Trigger offers 30-60 days after first delivery.
3. **Win back at-risk high spenders.** 22K customers worth 37% of revenue haven't bought in about a year. Target them first.
4. **Kill the new landing page and test bolder ideas.** This test proved small design changes don't move conversion here. Future tests should target changes big enough to clear the 0.34 pp detectable effect.

## How to run

```bash
pip install -r requirements.txt
python src/download_data.py        # downloads raw CSVs to data/raw/
python src/ecommerce_analysis.py   # runs the SQL, model, and charts
python src/ab_test.py              # A/B test readout
```

Outputs go to `reports/` (CSVs in `reports/tables/`, charts in `reports/figures/`, headline numbers in the two JSON files).

## Limitations

- Olist reviews are only left by some customers, and review timing varies, so review metrics describe reviewers, not all buyers.
- The late-delivery model controls for observable factors only. Unobserved ones (seller quality, product condition) could still play a part, though an effect this large is unlikely to be explained away.
- The A/B test ran 23 days in January 2017. A longer test would catch weekly cycles and any slow-building effects.
