-- Business Purpose: Track monthly gross revenue, net revenue, order volume, and active customers over time.
SELECT
    d.year_month,
    ROUND(SUM(CASE WHEN f.is_return = 0 THEN f.line_total ELSE 0 END), 2) AS gross_revenue,
    ROUND(SUM(f.line_total), 2) AS net_revenue,
    COUNT(DISTINCT CASE WHEN f.is_return = 0 THEN f.invoice_no END) AS completed_orders,
    SUM(f.quantity) AS net_units_sold
FROM fact_sales f
JOIN dim_date d ON f.date_key = d.date_key
GROUP BY d.year_month
ORDER BY d.year_month;
