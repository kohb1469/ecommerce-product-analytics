-- Monthly acquisition cohorts: share of new customers who come back and buy again
-- N months after their first purchase (customer_unique_id = a real person).
WITH purchases AS (
    SELECT customer_unique_id,
           DATE_TRUNC('month', order_purchase_timestamp) AS order_month
    FROM order_facts
    WHERE order_status NOT IN ('canceled', 'unavailable')
),
first_month AS (
    SELECT customer_unique_id, MIN(order_month) AS cohort_month
    FROM purchases GROUP BY 1
),
activity AS (
    SELECT DISTINCT f.cohort_month, p.customer_unique_id,
           DATE_DIFF('month', f.cohort_month, p.order_month) AS month_number
    FROM purchases p JOIN first_month f USING (customer_unique_id)
),
cohort_size AS (
    SELECT cohort_month, COUNT(*) AS new_customers FROM first_month GROUP BY 1
)
SELECT a.cohort_month,
       s.new_customers,
       a.month_number,
       COUNT(*)                                        AS active_customers,
       ROUND(100.0 * COUNT(*) / s.new_customers, 2)    AS retention_pct
FROM activity a JOIN cohort_size s USING (cohort_month)
GROUP BY 1, 2, 3
ORDER BY 1, 3;
