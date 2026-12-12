# SalesIQ — E-Commerce Sales Analytics & Business Intelligence Platform

**SalesIQ** is an end-to-end business intelligence and SQL analytics platform built on a **SQLite star schema**, an idempotent **Python ETL pipeline**, **15 analytical SQL queries**, **RFM customer segmentation**, an executed **Jupyter EDA notebook**, and a multi-page **Streamlit** executive dashboard.

> **Note:** This is a newly developed portfolio project analyzing historical transactions from the public UCI Online Retail dataset (`2010-12-01` to `2011-12-09`). Because the dataset does not contain product unit cost (`COGS`), SalesIQ strictly reports revenue, volume, and return metrics without fabricating profit margins.

---

## Business Problem

Raw e-commerce transaction exports often contain duplicate line items, missing customer identifiers, cancelled orders, and negative quantity returns. Without a governed analytical schema and consistent KPI definitions, leadership cannot reliably separate gross sales from net revenue, identify top revenue-contributing products, evaluate international market concentration, or target high-value customers at risk of churning.

---

## Project Overview & Features

- **Idempotent Star-Schema ETL (`src/etl.py`):** Validates raw Excel/CSV records, removes exact duplicates and invalid prices/quantities, preserves returns/cancellations, and atomically populates `fact_sales` and 4 conformed dimensions with foreign-key enforcement.
- **15 Analytical SQL Queries (`sql/analytics_queries/`):** Covers revenue, AOV, MoM growth (`LAG`), Pareto product contribution (`SUM() OVER`), repeat buyer rate, RFM scoring (`NTILE(4)`), and return/cancellation rates.
- **Interactive 8-Tab Streamlit Dashboard (`app.py`):**
  1. **Executive Overview:** Net revenue, completed orders, unique registered buyers, AOV, repeat rate, and MoM revenue trend.
  2. **Sales Performance:** Daily net revenue, day-of-week patterns, and monthly period comparison table.
  3. **Product Analytics:** Best-selling units, highest-revenue SKUs, and cumulative Pareto analysis.
  4. **Geographic Analytics:** Choropleth revenue map and top 10 international markets.
  5. **Customer Analytics:** Purchase frequency distribution, repeat buyer metrics, and RFM segmentation.
  6. **Returns & Cancellations:** Gross vs. net revenue reconciliation and monthly return rate trends.
  7. **SQL Query Explorer:** Predefined query browser + custom read-only `SELECT` / `WITH` runner (`PRAGMA query_only = ON`) with CSV export.
  8. **Data Quality & Methodology:** Cleaning audit metrics, KPI definitions, and dataset limitations.
- **Dynamic Dashboard Filters:** Historical date range, country multi-select, and product keyword search.

---

## Dataset Source & Attribution

- **Dataset:** [UCI Machine Learning Repository — Online Retail Dataset (ID 352)](https://archive.ics.uci.edu/dataset/352/online+retail)
- **Attribution:** Daqing Chen, Sai Liang Sain, and Kun Guo (2012/2015), licensed under **Creative Commons Attribution 4.0 International (CC BY 4.0)**.
- **Historical Coverage:** `2010-12-01` to `2011-12-09`.

---

## Technology Stack

- **Data & ETL:** Python 3.12, Pandas, NumPy, OpenPyXL
- **Database & SQL:** SQLite 3 (Star Schema, Foreign Keys, Indexes, `PRAGMA query_only`), SQLAlchemy
- **Visualizations & Notebooks:** Plotly, Matplotlib, Seaborn, Jupyter (`nbformat`, `nbclient`, `ipykernel`)
- **Dashboard & Testing:** Streamlit, Pytest, GitHub Actions

---

## ETL Architecture

```mermaid
flowchart LR
    UCI[UCI Online Retail .xlsx<br/>541,909 Raw Rows] --> Clean[Validate & Clean<br/>src/data_loader.py]
    Clean -->|Remove 5,268 exact dups<br/>& 2,512 invalid qty/price| Transform[Build Dimensions & Fact<br/>src/etl.py]
    Transform -->|Atomic Transaction| DB[(SQLite Star Schema<br/>data/sales_analytics.db)]
    DB -->|15 Analytical SQL Queries| Explorer[Read-Only SQL Explorer & KPIs]
    DB -->|Filtered Joins + RFM| UI[SalesIQ Streamlit Dashboard]
```

---

## Entity Relationship Diagram & Database Schema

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
        TEXT year_month
    }
    dim_country {
        INTEGER country_key PK
        TEXT country_name UK
    }
```

Full DDL and cleaning rationale are documented in [sql/schema.sql](sql/schema.sql) and [docs/database-schema.md](docs/database-schema.md).

---

## SQL Query Examples

All 15 executable queries live in `sql/analytics_queries/`:

- **Month-over-Month Growth (`06_mom_revenue_growth.sql`):**
  ```sql
  WITH monthly_revenue AS (
      SELECT d.year_month, ROUND(SUM(f.line_total), 2) AS net_revenue
      FROM fact_sales f
      JOIN dim_date d ON f.date_key = d.date_key
      GROUP BY d.year_month
  )
  SELECT
      year_month,
      net_revenue,
      LAG(net_revenue) OVER (ORDER BY year_month) AS prev_month_revenue,
      ROUND((net_revenue - LAG(net_revenue) OVER (ORDER BY year_month))
            * 100.0 / LAG(net_revenue) OVER (ORDER BY year_month), 2) AS mom_growth_pct
  FROM monthly_revenue;
  ```
- **Product Pareto Contribution (`15_product_pareto_contribution.sql`):** Uses `SUM(net_revenue) OVER (ORDER BY net_revenue DESC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)` to compute cumulative revenue percentage.

---

## KPI Definitions & Actual Dataset Statistics

### KPI Definitions
- **Gross Revenue:** `SUM(line_total)` across non-return lines (`is_return = 0`).
- **Net Revenue:** `SUM(line_total)` across all cleaned lines (`Gross Revenue - Returns/Cancellations`).
- **Average Order Value (AOV):** `Gross Revenue / COUNT(DISTINCT completed invoice_no)`.
- **Repeat Customer Rate:** Percentage of purchasing registered customers (`is_registered = 1`) with `2+` completed orders.

### Observed ETL & Business KPIs (UCI Online Retail)
- **Raw Workbook Rows:** `541,909` → **Duplicates Removed:** `5,268` → **Invalid Qty/Price Removed:** `2,512` → **Loaded `fact_sales` Rows:** `534,129` (`0` foreign-key violations).
- **Dimension Sizes:** `4,372` `dim_customer` (4,371 registered + 1 `UNKNOWN` guest bucket covering `132,565` guest lines), `3,938` `dim_product`, `305` `dim_date`, `38` `dim_country`.
- **Gross Revenue:** `£10,642,110.80` | **Return Adjustments (`9,251` lines):** `-£893,979.73` | **Net Revenue:** `£9,748,131.07`
- **Completed Orders:** `19,960` | **Cancelled Invoices:** `3,836` | **Average Order Value:** `£533.17`
- **Registered Purchasing Customers:** `4,338` | **Repeat Customers (`2+` orders):** `2,845` (**65.58%**)
- **Top Geographic Market:** United Kingdom (`£8,189,252.30`, **84.01%** of net revenue), followed by Netherlands (`2.92%`), EIRE (`2.70%`), Germany (`2.27%`), and France (`2.02%`).
- **Top Products:** Highest net revenue: `REGENCY CAKESTAND 3 TIER` (`£164,459.49`); highest net units: `POPCORN HOLDER` (`56,427` units).
- **RFM Segments (`14_rfm_analysis.sql`):** `Champions` (`1,366` buyers, `£6,735,211.33`), `Loyal Customers` (`760` buyers, `£1,211,025.51`), `Needs Attention / Dormant` (`1,356` buyers), `At-Risk High Spenders` (`200` buyers, `£292,035.14`), and `Recent / Promising` (`656` buyers).

---

## Generated Analytical Charts

![Monthly Revenue Trend](reports/figures/monthly_revenue_trend.png)

![Top Products and Markets](reports/figures/top_products_and_markets.png)

![RFM Segments](reports/figures/rfm_segments.png)

---

## Installation, Database Creation & Dashboard Startup

### 1. Create Virtual Environment & Install Dependencies

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Download Dataset & Build SQLite Star Schema

```bash
python scripts/build_database.py --download
```

This downloads `Online Retail.xlsx` into `data/raw/`, runs the idempotent ETL into `data/sales_analytics.db`, checks `PRAGMA integrity_check` and `PRAGMA foreign_key_check`, executes all 15 SQL queries, cross-checks key KPIs against Pandas, and writes `reports/bi_summary.json`.

### 3. Launch the SalesIQ Dashboard

```bash
streamlit run app.py
```

### 4. Run Automated Tests

```bash
pytest -v
```

---

## Project Structure

```text
sales-analytics-dashboard/
├── .github/workflows/ci.yml             # GitHub Actions pytest suite on Python 3.12
├── .streamlit/config.toml
├── docs/database-schema.md              # Star schema reference & cleaning rationale
├── notebooks/01_sales_analysis.ipynb    # Executed exploratory data analysis notebook
├── reports/
│   ├── bi_summary.json                  # Reproducible KPI & reconciliation report
│   └── figures/                         # Generated revenue, product, and RFM PNG charts
├── screenshots/.gitkeep
├── scripts/
│   ├── build_database.py                # End-to-end ETL builder & SQL/Pandas validator
│   └── download_data.py                 # Reproducible UCI Online Retail downloader
├── sql/
│   ├── schema.sql                       # SQLite star schema DDL & indexes
│   └── analytics_queries/               # 15 executable analytical SQL queries
├── src/
│   ├── analytics.py                     # Query loader, KPIs, Pareto & monthly analytics
│   ├── config.py                        # Paths, runtime SALESIQ_DB_PATH helper & attribution
│   ├── customer_segmentation.py         # RFM scoring & segment classification
│   ├── data_loader.py                   # Raw workbook reader & cleaning audit
│   ├── database.py                      # SQLite schema setup & PRAGMA query_only runner
│   ├── etl.py                           # Idempotent star-schema ETL loader
│   └── visualizations.py                # Interactive Plotly charts & choropleth map
├── tests/
│   ├── conftest.py                      # Synthetic multi-month retail DB fixture
│   ├── test_analytics_and_rfm.py
│   ├── test_app.py                      # Streamlit AppTest dashboard & filter tests
│   ├── test_etl_and_cleaning.py
│   └── test_sql_queries.py              # SQL vs Pandas parity & read-only guard tests
├── app.py                               # 8-tab SalesIQ Streamlit BI dashboard
├── README.md
└── requirements.txt
```

---

## Automated Test & Verification Results

- **Pytest Suite (`pytest -v`):** **7 passed** covering ETL cleaning/audit counts, schema validation, ETL idempotency, foreign-key integrity, all 15 SQL queries cross-checked against Pandas, read-only SQL mutation blocking, RFM segmentation, and Streamlit `AppTest` dashboard rendering + filtering + SQL explorer interactions.
- **Notebook Execution:** `notebooks/01_sales_analysis.ipynb` executed cleanly end-to-end via `nbclient`, generating all PNG figures in `reports/figures/`.
- **Live Streamlit Health Check:** Verified `GET /_stcore/health` (`200 ok`) and `GET /` (`200`) on the running Streamlit server.
- **Screenshots:** Live browser screenshots were not captured because Chrome remote debugging (`DevToolsActivePort`) was unavailable in the environment.

---

## Known Limitations

- **No Cost Data (`COGS`):** Dataset lacks unit cost fields, so profit and margin analysis cannot be computed without inventing assumptions.
- **Missing `CustomerID` on Guest Orders:** `132,565` lines lack a `CustomerID`; they are included in total revenue KPIs under `UNKNOWN` and excluded from customer-level RFM and repeat-buyer metrics.
- **Partial December 2011:** Dataset ends on `2011-12-09`, so `2011-12` represents a partial month when comparing MoM totals.

---

## Future Improvements

- Add cohort retention heatmaps by customer acquisition month (`first_purchase_month`).
- Add DuckDB or PostgreSQL backend adapter alongside SQLite for larger multi-million-row datasets.
- Add product market-basket association rules (frequent co-purchased SKU pairs).
