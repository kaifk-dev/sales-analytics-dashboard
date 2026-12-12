-- Business Purpose: Calculate Average Order Value (AOV) and average basket size across completed orders.
WITH order_totals AS (
    SELECT
        invoice_no,
        SUM(line_total) AS order_revenue,
        SUM(quantity) AS order_units
    FROM fact_sales
    WHERE is_return = 0
    GROUP BY invoice_no
)
SELECT
    COUNT(*) AS completed_orders,
    ROUND(AVG(order_revenue), 2) AS average_order_value,
    ROUND(AVG(order_units), 2) AS avg_units_per_order,
    ROUND(MAX(order_revenue), 2) AS max_order_value
FROM order_totals;
