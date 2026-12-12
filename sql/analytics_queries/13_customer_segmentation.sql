-- Business Purpose: Segment registered customers into revenue tiers using observed historical spend.
WITH customer_spend AS (
    SELECT
        c.customer_id,
        SUM(f.line_total) AS net_revenue,
        COUNT(DISTINCT CASE WHEN f.is_return = 0 THEN f.invoice_no END) AS order_count
    FROM fact_sales f
    JOIN dim_customer c ON f.customer_key = c.customer_key
    WHERE c.is_registered = 1
    GROUP BY c.customer_id
),
tiered AS (
    SELECT
        customer_id,
        net_revenue,
        order_count,
        CASE
            WHEN net_revenue >= 5000 THEN 'VIP (>= 5,000)'
            WHEN net_revenue >= 1500 THEN 'High-Value (1,500-4,999)'
            WHEN net_revenue >= 500 THEN 'Standard (500-1,499)'
            ELSE 'Occasional (< 500)'
        END AS spend_tier
    FROM customer_spend
)
SELECT
    spend_tier,
    COUNT(*) AS customer_count,
    ROUND(AVG(order_count), 2) AS avg_orders,
    ROUND(SUM(net_revenue), 2) AS tier_revenue,
    ROUND(SUM(net_revenue) * 100.0 / SUM(SUM(net_revenue)) OVER (), 2) AS revenue_share_pct
FROM tiered
GROUP BY spend_tier
ORDER BY tier_revenue DESC;
