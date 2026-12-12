-- Business Purpose: Quantify unique registered customers and compare revenue share vs unidentified guest orders.
SELECT
    COUNT(DISTINCT CASE WHEN c.is_registered = 1 THEN c.customer_id END) AS registered_customers,
    ROUND(SUM(CASE WHEN c.is_registered = 1 THEN f.line_total ELSE 0 END), 2) AS registered_net_revenue,
    ROUND(SUM(CASE WHEN c.is_registered = 0 THEN f.line_total ELSE 0 END), 2) AS guest_net_revenue
FROM fact_sales f
JOIN dim_customer c ON f.customer_key = c.customer_key;
