# Analytical Star Schema Documentation

## Entity Relationship Diagram

```mermaid
erDiagram
    dim_date ||--o{ fact_sales : "date_key"
    dim_customer ||--o{ fact_sales : "customer_key"
    dim_product ||--o{ fact_sales : "product_key"
    dim_country ||--o{ fact_sales : "country_key"

    fact_sales {
        INTEGER sales_key PK
        TEXT invoice_no
        TEXT invoice_timestamp
        INTEGER date_key FK
        INTEGER customer_key FK
        INTEGER product_key FK
        INTEGER country_key FK
        INTEGER quantity
        REAL unit_price
        REAL line_total
        INTEGER is_cancellation
        INTEGER is_return
    }

    dim_customer {
        INTEGER customer_key PK
        TEXT customer_id UK
        INTEGER is_registered
        TEXT primary_country
    }

    dim_product {
        INTEGER product_key PK
        TEXT stock_code UK
        TEXT description
        INTEGER is_non_product_fee
    }

    dim_date {
        INTEGER date_key PK
        TEXT full_date UK
        INTEGER year
        INTEGER quarter
        INTEGER month
        TEXT month_name
        TEXT year_month
        INTEGER day_of_month
        INTEGER day_of_week
        TEXT day_name
        INTEGER is_weekend
    }

    dim_country {
        INTEGER country_key PK
        TEXT country_name UK
    }
```

## Cleaning & Modeling Decisions

1. **Duplicate Removal:** Exact duplicate rows present in the raw workbook are removed before loading `fact_sales`.
2. **Invalid Price/Quantity Removal:** Rows with `UnitPrice <= 0` or `Quantity = 0` (such as internal stock adjustments or zero-priced entries) are excluded from financial aggregations.
3. **Preserved Return & Cancellation Rows:** Transactions whose `InvoiceNo` starts with `C` or with negative `Quantity` (paired with positive `UnitPrice`) are retained with `is_return = 1` so `SUM(line_total)` yields true **Net Revenue** while `SUM(CASE WHEN is_return = 0 THEN line_total ELSE 0 END)` yields **Gross Revenue**.
4. **Missing `CustomerID` Handling:** Guest/unidentified transactions are mapped to a single synthetic `customer_id = 'UNKNOWN'` (`is_registered = 0`) record in `dim_customer`. Revenue KPIs include all transactions, while customer-level analytics (repeat rate, lifetime revenue, RFM) filter `is_registered = 1`.
