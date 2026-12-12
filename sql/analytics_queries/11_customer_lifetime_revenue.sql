-- Business Purpose: Rank top 20 registered customers by observed historical lifetime net revenue.
SELECT
    c.customer_id,
    c.primary_country,
    COUNT(DISTINCT CASE WHEN f.is_return = 0 THEN f.invoice_no END) AS completed_orders,
    SUM(f.quantity) AS net_units,
    ROUND(SUM(f.line_total), 2) AS lifetime_net_revenue,
    MIN(d.full_date) AS first_purchase_date,
    MAX(d.full_date) AS last_purchase_date
FROM fact_sales f
JOIN dim_customer c ON f.customer_key = c.customer_key
JOIN dim_date d ON f.date_key = d.date_key
WHERE c.is_registered = 1
GROUP BY c.customer_key, c.customer_id, c.primary_country
ORDER BY lifetime_net_revenue DESC
LIMIT 20;
