-- Order fulfillment funnel: how many placed orders make it through each stage.
WITH stages AS (
    SELECT
        COUNT(*)                                                         AS placed,
        COUNT(*) FILTER (WHERE order_approved_at IS NOT NULL)            AS payment_approved,
        COUNT(*) FILTER (WHERE order_delivered_carrier_date IS NOT NULL) AS shipped,
        COUNT(*) FILTER (WHERE order_delivered_customer_date IS NOT NULL
                           AND order_status = 'delivered')               AS delivered,
        COUNT(*) FILTER (WHERE order_status = 'delivered'
                           AND review_score IS NOT NULL)                 AS reviewed,
        COUNT(*) FILTER (WHERE order_status = 'delivered'
                           AND review_score >= 4)                        AS reviewed_4_plus
    FROM order_facts
)
SELECT stage, orders,
       ROUND(100.0 * orders / FIRST_VALUE(orders) OVER (ORDER BY step), 2)  AS pct_of_placed,
       ROUND(100.0 * orders / LAG(orders) OVER (ORDER BY step), 2)          AS pct_of_previous
FROM (
    SELECT 1 AS step, 'Placed' AS stage, placed AS orders FROM stages UNION ALL
    SELECT 2, 'Payment approved', payment_approved FROM stages UNION ALL
    SELECT 3, 'Shipped', shipped FROM stages UNION ALL
    SELECT 4, 'Delivered', delivered FROM stages UNION ALL
    SELECT 5, 'Reviewed', reviewed FROM stages UNION ALL
    SELECT 6, 'Reviewed 4-5 stars', reviewed_4_plus FROM stages
)
ORDER BY step;
