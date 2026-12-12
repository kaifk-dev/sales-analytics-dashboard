-- Business Purpose: Count distinct completed sales invoices versus cancelled/return invoices.
SELECT
    COUNT(DISTINCT CASE WHEN is_return = 0 THEN invoice_no END) AS completed_orders,
    COUNT(DISTINCT CASE WHEN is_cancellation = 1 THEN invoice_no END) AS cancelled_orders,
    COUNT(DISTINCT invoice_no) AS total_invoices
FROM fact_sales;
