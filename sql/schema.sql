PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS dim_customer (
    customer_key INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id TEXT NOT NULL UNIQUE,
    is_registered INTEGER NOT NULL CHECK (is_registered IN (0, 1)),
    primary_country TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_product (
    product_key INTEGER PRIMARY KEY AUTOINCREMENT,
    stock_code TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL,
    is_non_product_fee INTEGER NOT NULL CHECK (is_non_product_fee IN (0, 1))
);

CREATE TABLE IF NOT EXISTS dim_date (
    date_key INTEGER PRIMARY KEY,
    full_date TEXT NOT NULL UNIQUE,
    year INTEGER NOT NULL,
    quarter INTEGER NOT NULL,
    month INTEGER NOT NULL,
    month_name TEXT NOT NULL,
    year_month TEXT NOT NULL,
    day_of_month INTEGER NOT NULL,
    day_of_week INTEGER NOT NULL,
    day_name TEXT NOT NULL,
    is_weekend INTEGER NOT NULL CHECK (is_weekend IN (0, 1))
);

CREATE TABLE IF NOT EXISTS dim_country (
    country_key INTEGER PRIMARY KEY AUTOINCREMENT,
    country_name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS fact_sales (
    sales_key INTEGER PRIMARY KEY AUTOINCREMENT,
    invoice_no TEXT NOT NULL,
    invoice_timestamp TEXT NOT NULL,
    date_key INTEGER NOT NULL,
    customer_key INTEGER NOT NULL,
    product_key INTEGER NOT NULL,
    country_key INTEGER NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price REAL NOT NULL CHECK (unit_price > 0),
    line_total REAL NOT NULL,
    is_cancellation INTEGER NOT NULL CHECK (is_cancellation IN (0, 1)),
    is_return INTEGER NOT NULL CHECK (is_return IN (0, 1)),
    FOREIGN KEY (date_key) REFERENCES dim_date(date_key),
    FOREIGN KEY (customer_key) REFERENCES dim_customer(customer_key),
    FOREIGN KEY (product_key) REFERENCES dim_product(product_key),
    FOREIGN KEY (country_key) REFERENCES dim_country(country_key)
);

CREATE TABLE IF NOT EXISTS etl_metadata (
    run_id INTEGER PRIMARY KEY AUTOINCREMENT,
    executed_at TEXT NOT NULL,
    raw_rows INTEGER NOT NULL,
    duplicates_removed INTEGER NOT NULL,
    invalid_rows_removed INTEGER NOT NULL,
    missing_customer_id_rows INTEGER NOT NULL,
    return_rows_preserved INTEGER NOT NULL,
    loaded_fact_rows INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_fact_sales_date_key ON fact_sales(date_key);
CREATE INDEX IF NOT EXISTS idx_fact_sales_customer_key ON fact_sales(customer_key);
CREATE INDEX IF NOT EXISTS idx_fact_sales_product_key ON fact_sales(product_key);
CREATE INDEX IF NOT EXISTS idx_fact_sales_country_key ON fact_sales(country_key);
CREATE INDEX IF NOT EXISTS idx_fact_sales_invoice_no ON fact_sales(invoice_no);
CREATE INDEX IF NOT EXISTS idx_fact_sales_return ON fact_sales(is_return, is_cancellation);
CREATE INDEX IF NOT EXISTS idx_dim_date_year_month ON dim_date(year_month);
