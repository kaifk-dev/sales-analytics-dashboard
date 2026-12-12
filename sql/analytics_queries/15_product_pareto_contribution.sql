-- Business Purpose: Evaluate product Pareto concentration via cumulative revenue contribution percentages.
WITH product_rev AS (
    SELECT
        p.stock_code,
        p.description,
        ROUND(SUM(f.line_total), 2) AS net_revenue
    FROM fact_sales f
    JOIN dim_product p ON f.product_key = p.product_key
    WHERE p.is_non_product_fee = 0
    GROUP BY p.product_key, p.stock_code, p.description
    HAVING net_revenue > 0
)
SELECT
    stock_code,
    description,
    net_revenue,
    ROUND(net_revenue * 100.0 / SUM(net_revenue) OVER (), 4) AS revenue_pct,
    ROUND(
        SUM(net_revenue) OVER (ORDER BY net_revenue DESC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
        * 100.0 / SUM(net_revenue) OVER (),
        2
    ) AS cumulative_revenue_pct
FROM product_rev
ORDER BY net_revenue DESC
LIMIT 25;
