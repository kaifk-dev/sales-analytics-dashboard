-- Business Purpose: Monitor monthly return and cancellation line-item rates and monetary impact.
SELECT
    d.year_month,
    COUNT(*) AS total_lines,
    SUM(f.is_return) AS return_lines,
    SUM(f.is_cancellation) AS cancellation_lines,
    ROUND(SUM(f.is_return) * 100.0 / COUNT(*), 2) AS return_line_rate_pct,
    ROUND(ABS(SUM(CASE WHEN f.is_return = 1 THEN f.line_total ELSE 0 END)), 2) AS return_value
FROM fact_sales f
JOIN dim_date d ON f.date_key = d.date_key
GROUP BY d.year_month
ORDER BY d.year_month;
