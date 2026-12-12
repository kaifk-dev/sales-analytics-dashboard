-- Business Purpose: Compute Month-over-Month (MoM) net revenue growth using LAG window functions.
WITH monthly_revenue AS (
    SELECT
        d.year_month,
        ROUND(SUM(f.line_total), 2) AS net_revenue
    FROM fact_sales f
    JOIN dim_date d ON f.date_key = d.date_key
    GROUP BY d.year_month
)
SELECT
    year_month,
    net_revenue,
    LAG(net_revenue) OVER (ORDER BY year_month) AS prev_month_revenue,
    ROUND(
        CASE
            WHEN LAG(net_revenue) OVER (ORDER BY year_month) IS NULL
                 OR LAG(net_revenue) OVER (ORDER BY year_month) = 0 THEN NULL
            ELSE ((net_revenue - LAG(net_revenue) OVER (ORDER BY year_month))
                  / LAG(net_revenue) OVER (ORDER BY year_month)) * 100.0
        END,
        2
    ) AS mom_growth_pct
FROM monthly_revenue
ORDER BY year_month;
