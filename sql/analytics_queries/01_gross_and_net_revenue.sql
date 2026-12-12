-- Business Purpose: Measure total gross sales revenue, return/cancellation deductions, and net revenue.
SELECT
    ROUND(SUM(CASE WHEN is_return = 0 THEN line_total ELSE 0 END), 2) AS gross_revenue,
    ROUND(SUM(CASE WHEN is_return = 1 THEN line_total ELSE 0 END), 2) AS return_adjustment,
    ROUND(SUM(line_total), 2) AS net_revenue,
    COUNT(*) AS total_line_items
FROM fact_sales;
