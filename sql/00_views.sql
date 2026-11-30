-- Base views over the raw Olist CSVs. Analysis window: Jan 2017 - Aug 2018
-- (complete months only; 2016 and Sep-Oct 2018 contain only a handful of orders).

CREATE OR REPLACE VIEW orders AS
SELECT * FROM read_csv_auto('data/raw/olist_orders_dataset.csv')
WHERE order_purchase_timestamp >= '2017-01-01' AND order_purchase_timestamp < '2018-09-01';

CREATE OR REPLACE VIEW items     AS SELECT * FROM read_csv_auto('data/raw/olist_order_items_dataset.csv');
CREATE OR REPLACE VIEW payments  AS SELECT * FROM read_csv_auto('data/raw/olist_order_payments_dataset.csv');
CREATE OR REPLACE VIEW reviews   AS SELECT * FROM read_csv_auto('data/raw/olist_order_reviews_dataset.csv');
CREATE OR REPLACE VIEW customers AS SELECT * FROM read_csv_auto('data/raw/olist_customers_dataset.csv');
CREATE OR REPLACE VIEW products  AS SELECT * FROM read_csv_auto('data/raw/olist_products_dataset.csv');
CREATE OR REPLACE VIEW category_en AS SELECT * FROM read_csv_auto('data/raw/product_category_name_translation.csv');

-- One row per order with value, customer, and (first) review.
CREATE OR REPLACE VIEW order_facts AS
WITH item_value AS (
    SELECT order_id,
           SUM(price)         AS item_value,
           SUM(freight_value) AS freight_value,
           COUNT(*)           AS n_items
    FROM items GROUP BY order_id
),
first_review AS (
    SELECT order_id, review_score
    FROM (SELECT order_id, review_score,
                 ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY review_creation_date) AS rn
          FROM reviews) WHERE rn = 1
)
SELECT o.order_id,
       c.customer_unique_id,
       c.customer_state,
       o.order_status,
       o.order_purchase_timestamp,
       o.order_approved_at,
       o.order_delivered_carrier_date,
       o.order_delivered_customer_date,
       o.order_estimated_delivery_date,
       iv.item_value,
       iv.freight_value,
       iv.n_items,
       r.review_score
FROM orders o
JOIN customers c USING (customer_id)
LEFT JOIN item_value iv USING (order_id)
LEFT JOIN first_review r USING (order_id);
