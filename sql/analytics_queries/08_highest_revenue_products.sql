-- Business Purpose: Rank top 15 physical products generating the highest net revenue.
SELECT
    p.stock_code,
    p.description,
    ROUND(SUM(f.line_total), 2) AS net_revenue,
    SUM(f.quantity) AS net_units_sold,
    ROUND(AVG(f.unit_price), 2) AS avg_unit_price
FROM fact_sales f
JOIN dim_product p ON f.product_key = p.product_key
WHERE p.is_non_product_fee = 0
GROUP BY p.product_key, p.stock_code, p.description
ORDER BY net_revenue DESC
LIMIT 15;
