-- Category scorecard: revenue, order volume, late-delivery rate, and review score.
WITH item_cat AS (
    SELECT i.order_id,
           COALESCE(e.product_category_name_english, 'unknown') AS category,
           i.price
    FROM items i
    LEFT JOIN products p USING (product_id)
    LEFT JOIN category_en e USING (product_category_name)
)
SELECT ic.category,
       COUNT(DISTINCT ic.order_id)                                   AS orders,
       ROUND(SUM(ic.price), 0)                                       AS revenue_brl,
       ROUND(100.0 * AVG(CASE WHEN f.order_delivered_customer_date > f.order_estimated_delivery_date
                              THEN 1 ELSE 0 END), 1)                 AS late_pct,
       ROUND(AVG(f.review_score), 2)                                 AS avg_review
FROM item_cat ic
JOIN order_facts f USING (order_id)
WHERE f.order_status = 'delivered'
GROUP BY 1
HAVING COUNT(DISTINCT ic.order_id) >= 500
ORDER BY revenue_brl DESC;
