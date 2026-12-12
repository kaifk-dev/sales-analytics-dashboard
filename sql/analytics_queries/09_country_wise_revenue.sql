-- Business Purpose: Compare international markets by net revenue, order volume, and revenue share.
SELECT
    co.country_name,
    ROUND(SUM(f.line_total), 2) AS net_revenue,
    COUNT(DISTINCT CASE WHEN f.is_return = 0 THEN f.invoice_no END) AS completed_orders,
    COUNT(DISTINCT CASE WHEN c.is_registered = 1 THEN c.customer_id END) AS unique_customers,
    ROUND(SUM(f.line_total) * 100.0 / SUM(SUM(f.line_total)) OVER (), 2) AS revenue_share_pct
FROM fact_sales f
JOIN dim_country co ON f.country_key = co.country_key
JOIN dim_customer c ON f.customer_key = c.customer_key
GROUP BY co.country_key, co.country_name
ORDER BY net_revenue DESC;
