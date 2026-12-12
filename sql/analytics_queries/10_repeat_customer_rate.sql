-- Business Purpose: Measure customer retention via the share of registered buyers placing 2+ orders.
WITH customer_orders AS (
    SELECT
        c.customer_id,
        COUNT(DISTINCT f.invoice_no) AS purchase_count
    FROM fact_sales f
    JOIN dim_customer c ON f.customer_key = c.customer_key
    WHERE c.is_registered = 1 AND f.is_return = 0
    GROUP BY c.customer_id
)
SELECT
    COUNT(*) AS total_purchasing_customers,
    SUM(CASE WHEN purchase_count >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
    SUM(CASE WHEN purchase_count = 1 THEN 1 ELSE 0 END) AS one_time_customers,
    ROUND(SUM(CASE WHEN purchase_count >= 2 THEN 1.0 ELSE 0.0 END) * 100.0 / COUNT(*), 2) AS repeat_customer_rate_pct
FROM customer_orders;
