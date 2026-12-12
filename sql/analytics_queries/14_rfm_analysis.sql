-- Business Purpose: Perform SQL-based RFM (Recency, Frequency, Monetary) scoring across registered buyers.
WITH reference_date AS (
    SELECT DATE(MAX(full_date), '+1 day') AS ref_date FROM dim_date
),
rfm_raw AS (
    SELECT
        c.customer_id,
        CAST(JULIANDAY((SELECT ref_date FROM reference_date)) - JULIANDAY(MAX(d.full_date)) AS INTEGER) AS recency_days,
        COUNT(DISTINCT f.invoice_no) AS frequency,
        ROUND(SUM(f.line_total), 2) AS monetary
    FROM fact_sales f
    JOIN dim_customer c ON f.customer_key = c.customer_key
    JOIN dim_date d ON f.date_key = d.date_key
    WHERE c.is_registered = 1 AND f.is_return = 0
    GROUP BY c.customer_id
    HAVING monetary > 0
),
rfm_scores AS (
    SELECT
        customer_id,
        recency_days,
        frequency,
        monetary,
        NTILE(4) OVER (ORDER BY recency_days DESC) AS r_score,
        NTILE(4) OVER (ORDER BY frequency ASC) AS f_score,
        NTILE(4) OVER (ORDER BY monetary ASC) AS m_score
    FROM rfm_raw
),
segmented AS (
    SELECT
        *,
        CASE
            WHEN r_score >= 3 AND f_score >= 3 AND m_score >= 3 THEN 'Champions'
            WHEN f_score >= 3 AND m_score >= 2 THEN 'Loyal Customers'
            WHEN r_score >= 3 AND f_score <= 2 THEN 'Recent / Promising'
            WHEN r_score <= 2 AND m_score >= 3 THEN 'At-Risk High Spenders'
            ELSE 'Needs Attention / Dormant'
        END AS rfm_segment
    FROM rfm_scores
)
SELECT
    rfm_segment,
    COUNT(*) AS customer_count,
    ROUND(AVG(recency_days), 1) AS avg_recency_days,
    ROUND(AVG(frequency), 2) AS avg_frequency,
    ROUND(SUM(monetary), 2) AS total_segment_revenue
FROM segmented
GROUP BY rfm_segment
ORDER BY total_segment_revenue DESC;
