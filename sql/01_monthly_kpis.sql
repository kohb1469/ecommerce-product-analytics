-- Monthly business KPIs: orders, GMV, average order value, active customers.
-- GMV = item price + freight on orders that were not canceled or unavailable.
SELECT DATE_TRUNC('month', order_purchase_timestamp)             AS month,
       COUNT(*)                                                   AS orders,
       ROUND(SUM(item_value + freight_value), 0)                  AS gmv_brl,
       ROUND(AVG(item_value + freight_value), 2)                  AS aov_brl,
       COUNT(DISTINCT customer_unique_id)                         AS active_customers
FROM order_facts
WHERE order_status NOT IN ('canceled', 'unavailable')
  AND item_value IS NOT NULL
GROUP BY 1
ORDER BY 1;
