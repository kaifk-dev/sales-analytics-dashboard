-- Business Purpose: Identify top 15 best-selling physical products by net units sold.
SELECT
    p.stock_code,
    p.description,
    SUM(f.quantity) AS net_units_sold,
    ROUND(SUM(f.line_total), 2) AS net_revenue,
    COUNT(DISTINCT f.invoice_no) AS order_appearances
FROM fact_sales f
JOIN dim_product p ON f.product_key = p.product_key
WHERE p.is_non_product_fee = 0
GROUP BY p.product_key, p.stock_code, p.description
ORDER BY net_units_sold DESC
LIMIT 15;
