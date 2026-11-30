-- Customer experience: how delivery speed relative to the promised date drives review scores.
WITH delivered AS (
    SELECT order_id, review_score,
           DATE_DIFF('day', CAST(order_estimated_delivery_date AS DATE),
                            CAST(order_delivered_customer_date AS DATE)) AS days_vs_promise
    FROM order_facts
    WHERE order_status = 'delivered'
      AND order_delivered_customer_date IS NOT NULL
      AND review_score IS NOT NULL
)
SELECT CASE
         WHEN days_vs_promise <= -10 THEN '1) 10+ days early'
         WHEN days_vs_promise <= -1  THEN '2) 1-9 days early'
         WHEN days_vs_promise = 0    THEN '3) On the promised day'
         WHEN days_vs_promise <= 3   THEN '4) 1-3 days late'
         WHEN days_vs_promise <= 7   THEN '5) 4-7 days late'
         ELSE                             '6) 8+ days late'
       END                                                   AS delivery_bucket,
       COUNT(*)                                              AS orders,
       ROUND(AVG(review_score), 2)                           AS avg_review,
       ROUND(100.0 * AVG(CASE WHEN review_score <= 2 THEN 1 ELSE 0 END), 1) AS pct_1_2_star,
       ROUND(100.0 * AVG(CASE WHEN review_score = 5 THEN 1 ELSE 0 END), 1)  AS pct_5_star
FROM delivered
GROUP BY 1
ORDER BY 1;
