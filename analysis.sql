-- Delivery SLA analysis, Olist public dataset (99,441 orders, Sep 2016 - Oct 2018).
-- Each query is named with "-- name:" so analysis/run_queries.py can run them all
-- and write one CSV per result.

-- name: q1_status_mix
-- What the order book looks like before any delivery question is asked.
SELECT order_status,
       COUNT(*) AS orders,
       ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM orders), 2) AS pct_of_orders
FROM orders
GROUP BY order_status
ORDER BY orders DESC;

-- name: q2_late_rate_overall
-- The promise, measured: how often the customer got the parcel after the date
-- the marketplace promised, and how early the promise usually was.
WITH delivered AS (
  SELECT order_id,
         julianday(date(order_delivered_customer_date)) - julianday(date(order_estimated_delivery_date)) AS days_vs_promise,
         julianday(date(order_delivered_customer_date)) - julianday(date(order_purchase_timestamp))   AS actual_days,
         julianday(date(order_estimated_delivery_date)) - julianday(date(order_purchase_timestamp))   AS promised_days
  FROM orders
  WHERE order_status = 'delivered'
    AND order_delivered_customer_date IS NOT NULL
    AND order_estimated_delivery_date IS NOT NULL
)
SELECT COUNT(*)                                            AS delivered_orders,
       SUM(CASE WHEN days_vs_promise > 0 THEN 1 ELSE 0 END) AS late_orders,
       ROUND(100.0 * SUM(CASE WHEN days_vs_promise > 0 THEN 1 ELSE 0 END) / COUNT(*), 2) AS late_pct,
       ROUND(AVG(actual_days), 1)                          AS avg_actual_days,
       ROUND(AVG(promised_days), 1)                        AS avg_promised_days,
       ROUND(AVG(-days_vs_promise), 1)                     AS avg_days_early,
       ROUND(AVG(CASE WHEN days_vs_promise > 0 THEN days_vs_promise END), 1) AS avg_days_late_when_late
FROM delivered;

-- name: q3_late_rate_by_state
-- Where the promise breaks. States with at least 500 delivered orders.
WITH delivered AS (
  SELECT o.order_id, c.customer_state,
         julianday(date(o.order_delivered_customer_date)) - julianday(date(o.order_estimated_delivery_date)) AS days_vs_promise
  FROM orders o
  JOIN customers c ON c.customer_id = o.customer_id
  WHERE o.order_status = 'delivered' AND o.order_delivered_customer_date IS NOT NULL
)
SELECT customer_state,
       COUNT(*) AS delivered_orders,
       SUM(CASE WHEN days_vs_promise > 0 THEN 1 ELSE 0 END) AS late_orders,
       ROUND(100.0 * SUM(CASE WHEN days_vs_promise > 0 THEN 1 ELSE 0 END) / COUNT(*), 2) AS late_pct,
       ROUND(AVG(-days_vs_promise), 1) AS avg_days_early
FROM delivered
GROUP BY customer_state
HAVING COUNT(*) >= 500
ORDER BY late_pct DESC;

-- name: q4_review_by_lateness
-- What a late delivery costs in the only satisfaction signal in the data.
WITH delivered AS (
  SELECT o.order_id,
         julianday(date(o.order_delivered_customer_date)) - julianday(date(o.order_estimated_delivery_date)) AS days_vs_promise
  FROM orders o
  WHERE o.order_status = 'delivered' AND o.order_delivered_customer_date IS NOT NULL
),
one_review AS (
  SELECT order_id, AVG(review_score) AS score FROM reviews GROUP BY order_id
)
SELECT CASE
         WHEN d.days_vs_promise <= -1 THEN '1. Early by a day or more'
         WHEN d.days_vs_promise = 0  THEN '2. On the promised day'
         WHEN d.days_vs_promise <= 3 THEN '3. Late by 1-3 days'
         WHEN d.days_vs_promise <= 7 THEN '4. Late by 4-7 days'
         WHEN d.days_vs_promise <= 14 THEN '5. Late by 8-14 days'
         ELSE '6. Late by 15+ days'
       END AS lateness_bucket,
       COUNT(*) AS orders,
       ROUND(AVG(r.score), 2) AS avg_review_score,
       ROUND(100.0 * SUM(CASE WHEN r.score <= 2 THEN 1 ELSE 0 END) / COUNT(*), 1) AS pct_1_or_2_star
FROM delivered d
JOIN one_review r ON r.order_id = d.order_id
GROUP BY lateness_bucket
ORDER BY lateness_bucket;

-- name: q5_repeat_purchase_by_first_order_lateness
-- Does a late first delivery cost the next order? One row per customer with a
-- delivered order; repeat means a second delivered order within 180 days.
WITH delivered AS (
  SELECT o.order_id, c.customer_unique_id,
         o.order_purchase_timestamp AS purchased,
         julianday(date(o.order_delivered_customer_date)) - julianday(date(o.order_estimated_delivery_date)) AS days_vs_promise
  FROM orders o
  JOIN customers c ON c.customer_id = o.customer_id
  WHERE o.order_status = 'delivered' AND o.order_delivered_customer_date IS NOT NULL
),
firsts AS (
  SELECT customer_unique_id, MIN(purchased) AS first_purchased
  FROM delivered
  GROUP BY customer_unique_id
),
first_row AS (
  SELECT d.customer_unique_id, d.days_vs_promise, d.purchased
  FROM delivered d
  JOIN firsts f
    ON f.customer_unique_id = d.customer_unique_id
   AND f.first_purchased = d.purchased
),
second_order AS (
  SELECT d.customer_unique_id, MIN(d.purchased) AS second_purchased
  FROM delivered d
  JOIN firsts f ON f.customer_unique_id = d.customer_unique_id
  WHERE d.purchased > f.first_purchased
  GROUP BY d.customer_unique_id
)
SELECT CASE WHEN fr.days_vs_promise > 0 THEN 'First order late' ELSE 'First order on time or early' END AS first_delivery,
       COUNT(*) AS customers,
       SUM(CASE WHEN s.second_purchased IS NOT NULL
                 AND julianday(date(s.second_purchased)) - julianday(date(fr.purchased)) <= 180
                THEN 1 ELSE 0 END) AS repeated_within_180_days,
       ROUND(100.0 * SUM(CASE WHEN s.second_purchased IS NOT NULL
                 AND julianday(date(s.second_purchased)) - julianday(date(fr.purchased)) <= 180
                THEN 1 ELSE 0 END) / COUNT(*), 2) AS repeat_pct
FROM first_row fr
LEFT JOIN second_order s ON s.customer_unique_id = fr.customer_unique_id
GROUP BY first_delivery
ORDER BY first_delivery;

-- name: q6_late_rate_by_seller_volume
-- Is lateness concentrated in a few sellers, or spread across the long tail?
WITH delivered AS (
  SELECT o.order_id,
         julianday(date(o.order_delivered_customer_date)) - julianday(date(o.order_estimated_delivery_date)) AS days_vs_promise
  FROM orders o
  WHERE o.order_status = 'delivered' AND o.order_delivered_customer_date IS NOT NULL
),
seller_orders AS (
  SELECT DISTINCT i.seller_id, d.order_id, d.days_vs_promise
  FROM order_items i
  JOIN delivered d ON d.order_id = i.order_id
),
seller_stats AS (
  SELECT seller_id, COUNT(*) AS orders,
         SUM(CASE WHEN days_vs_promise > 0 THEN 1 ELSE 0 END) AS late_orders
  FROM seller_orders
  GROUP BY seller_id
  HAVING COUNT(*) >= 50
)
SELECT volume_quintile,
       COUNT(*) AS sellers,
       SUM(orders) AS orders,
       ROUND(100.0 * SUM(late_orders) / SUM(orders), 2) AS late_pct
FROM (
  SELECT seller_id, orders, late_orders,
         NTILE(5) OVER (ORDER BY orders DESC) AS volume_quintile
  FROM seller_stats
)
GROUP BY volume_quintile
ORDER BY volume_quintile;

-- name: q7_monthly_late_rate
-- The trend a business review would look at. 2016 has too few orders to read.
WITH delivered AS (
  SELECT o.order_purchase_timestamp AS purchased,
         julianday(date(o.order_delivered_customer_date)) - julianday(date(o.order_estimated_delivery_date)) AS days_vs_promise
  FROM orders o
  WHERE o.order_status = 'delivered' AND o.order_delivered_customer_date IS NOT NULL
)
SELECT strftime('%Y-%m', purchased) AS month,
       COUNT(*) AS delivered_orders,
       ROUND(100.0 * SUM(CASE WHEN days_vs_promise > 0 THEN 1 ELSE 0 END) / COUNT(*), 2) AS late_pct
FROM delivered
GROUP BY month
HAVING COUNT(*) >= 200
ORDER BY month;

-- name: q8_promise_buffer_by_state
-- How loose the promise is: promised days minus actual days, by state.
WITH delivered AS (
  SELECT c.customer_state,
         julianday(date(o.order_estimated_delivery_date)) - julianday(date(o.order_delivered_customer_date)) AS buffer_days,
         julianday(date(o.order_estimated_delivery_date)) - julianday(date(o.order_purchase_timestamp))   AS promised_days
  FROM orders o
  JOIN customers c ON c.customer_id = o.customer_id
  WHERE o.order_status = 'delivered' AND o.order_delivered_customer_date IS NOT NULL
)
SELECT customer_state,
       COUNT(*) AS delivered_orders,
       ROUND(AVG(promised_days), 1) AS avg_promised_days,
       ROUND(AVG(buffer_days), 1)   AS avg_buffer_days,
       ROUND(AVG(CASE WHEN buffer_days < 0 THEN -buffer_days END), 1) AS avg_overrun_when_late
FROM delivered
GROUP BY customer_state
HAVING COUNT(*) >= 500
ORDER BY avg_buffer_days DESC;

-- name: q9_freight_share_by_state
-- Freight as a share of item value, by state. The cost side of a distance problem.
WITH item_value AS (
  SELECT o.order_id, c.customer_state,
         SUM(i.price) AS items,
         SUM(i.freight_value) AS freight
  FROM orders o
  JOIN customers c ON c.customer_id = o.customer_id
  JOIN order_items i ON i.order_id = o.order_id
  WHERE o.order_status = 'delivered'
  GROUP BY o.order_id, c.customer_state
)
SELECT customer_state,
       COUNT(*) AS orders,
       ROUND(AVG(items), 2) AS avg_item_value,
       ROUND(AVG(freight), 2) AS avg_freight,
       ROUND(100.0 * SUM(freight) / SUM(items), 2) AS freight_pct_of_item_value
FROM item_value
GROUP BY customer_state
HAVING COUNT(*) >= 500
ORDER BY freight_pct_of_item_value DESC;
