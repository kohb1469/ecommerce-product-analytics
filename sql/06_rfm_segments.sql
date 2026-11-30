-- RFM segmentation (recency, frequency, monetary) as of the end of the analysis window.
WITH cust AS (
    SELECT customer_unique_id,
           DATE_DIFF('day', MAX(order_purchase_timestamp), TIMESTAMP '2018-09-01') AS recency_days,
           COUNT(DISTINCT order_id)                                               AS frequency,
           SUM(item_value + freight_value)                                        AS monetary
    FROM order_facts
    WHERE order_status NOT IN ('canceled', 'unavailable') AND item_value IS NOT NULL
    GROUP BY 1
),
scored AS (
    SELECT *,
           NTILE(4) OVER (ORDER BY recency_days DESC) AS r_score,   -- 4 = most recent
           NTILE(4) OVER (ORDER BY monetary)          AS m_score    -- 4 = highest spend
    FROM cust
),
segmented AS (
    SELECT *,
           CASE
             WHEN frequency >= 2 AND r_score >= 3              THEN 'Loyal repeat buyers'
             WHEN frequency >= 2                               THEN 'Lapsed repeat buyers'
             WHEN r_score >= 3 AND m_score >= 3                THEN 'Recent high spenders'
             WHEN r_score >= 3                                 THEN 'Recent one-time buyers'
             WHEN m_score >= 3                                 THEN 'At-risk high spenders'
             ELSE                                                   'Dormant one-time buyers'
           END AS segment
    FROM scored
)
SELECT segment,
       COUNT(*)                                        AS customers,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_customers,
       ROUND(SUM(monetary), 0)                         AS revenue_brl,
       ROUND(100.0 * SUM(monetary) / SUM(SUM(monetary)) OVER (), 1) AS pct_revenue,
       ROUND(AVG(recency_days), 0)                     AS avg_recency_days,
       ROUND(AVG(frequency), 2)                        AS avg_orders,
       ROUND(AVG(monetary), 2)                         AS avg_spend_brl
FROM segmented
GROUP BY 1
ORDER BY revenue_brl DESC;
