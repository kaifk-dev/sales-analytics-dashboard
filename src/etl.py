"""Idempotent transactional ETL pipeline loading the analytical star schema."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from src.config import DB_PATH, RAW_XLSX_PATH, SCHEMA_SQL_PATH
from src.data_loader import CleaningStats, clean_retail_transactions, load_raw_retail_data
from src.database import get_connection, init_schema, verify_database_integrity


def _prepare_dimension_frames(cleaned_df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Derive deduplicated dimension DataFrames from cleaned transaction rows."""
    # dim_customer: keep most frequent country per CustomerID
    cust_agg = (
        cleaned_df.groupby(["CustomerID_clean", "is_registered"], as_index=False)["Country"]
        .agg(lambda s: s.mode().iloc[0] if not s.mode().empty else s.iloc[0])
        .rename(columns={"CustomerID_clean": "customer_id", "Country": "primary_country"})
        .sort_values("customer_id")
        .reset_index(drop=True)
    )

    # dim_product: keep representative non-empty description per StockCode
    prod_agg = (
        cleaned_df.groupby(["StockCode"], as_index=False)
        .agg(
            description=("Description", lambda s: s.mode().iloc[0] if not s.mode().empty else s.iloc[0]),
            is_non_product_fee=("is_non_product_fee", "max"),
        )
        .rename(columns={"StockCode": "stock_code"})
        .sort_values("stock_code")
        .reset_index(drop=True)
    )

    # dim_country
    country_df = (
        pd.DataFrame({"country_name": sorted(cleaned_df["Country"].unique().tolist())})
    )

    # dim_date
    unique_dates = pd.Series(cleaned_df["InvoiceDate"].dt.normalize().unique()).sort_values()
    date_df = pd.DataFrame({"dt": unique_dates})
    date_df["date_key"] = date_df["dt"].dt.strftime("%Y%m%d").astype(int)
    date_df["full_date"] = date_df["dt"].dt.strftime("%Y-%m-%d")
    date_df["year"] = date_df["dt"].dt.year.astype(int)
    date_df["quarter"] = date_df["dt"].dt.quarter.astype(int)
    date_df["month"] = date_df["dt"].dt.month.astype(int)
    date_df["month_name"] = date_df["dt"].dt.strftime("%b")
    date_df["year_month"] = date_df["dt"].dt.strftime("%Y-%m")
    date_df["day_of_month"] = date_df["dt"].dt.day.astype(int)
    date_df["day_of_week"] = date_df["dt"].dt.day_of_week.astype(int)
    date_df["day_name"] = date_df["dt"].dt.strftime("%a")
    date_df["is_weekend"] = date_df["day_of_week"].isin([5, 6]).astype(int)

    return {
        "dim_customer": cust_agg,
        "dim_product": prod_agg,
        "dim_country": country_df,
        "dim_date": date_df.drop(columns=["dt"]),
    }


def load_star_schema(
    db_path: Path | str,
    cleaned_df: pd.DataFrame,
    stats: CleaningStats,
    schema_path: Path | str = SCHEMA_SQL_PATH,
) -> dict[str, Any]:
    """Idempotently load dimensions and fact_sales inside an atomic SQLite transaction."""
    dims = _prepare_dimension_frames(cleaned_df)
    now_utc = datetime.now(timezone.utc).isoformat(timespec="seconds")

    with get_connection(db_path, read_only=False) as conn:
        init_schema(conn, schema_path=schema_path)

        with conn:
            # Clear existing tables in FK-safe order for full idempotency
            conn.execute("DELETE FROM fact_sales;")
            conn.execute("DELETE FROM dim_customer;")
            conn.execute("DELETE FROM dim_product;")
            conn.execute("DELETE FROM dim_date;")
            conn.execute("DELETE FROM dim_country;")
            conn.execute("DELETE FROM etl_metadata;")

            conn.executemany(
                "INSERT INTO dim_customer (customer_id, is_registered, primary_country) VALUES (?, ?, ?);",
                list(dims["dim_customer"][["customer_id", "is_registered", "primary_country"]].itertuples(index=False, name=None)),
            )
            conn.executemany(
                "INSERT INTO dim_product (stock_code, description, is_non_product_fee) VALUES (?, ?, ?);",
                list(dims["dim_product"][["stock_code", "description", "is_non_product_fee"]].itertuples(index=False, name=None)),
            )
            conn.executemany(
                "INSERT INTO dim_country (country_name) VALUES (?);",
                list(dims["dim_country"][["country_name"]].itertuples(index=False, name=None)),
            )
            conn.executemany(
                """
                INSERT INTO dim_date (
                    date_key, full_date, year, quarter, month, month_name,
                    year_month, day_of_month, day_of_week, day_name, is_weekend
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                list(
                    dims["dim_date"][
                        [
                            "date_key",
                            "full_date",
                            "year",
                            "quarter",
                            "month",
                            "month_name",
                            "year_month",
                            "day_of_month",
                            "day_of_week",
                            "day_name",
                            "is_weekend",
                        ]
                    ].itertuples(index=False, name=None)
                ),
            )

            cust_map = {
                row["customer_id"]: int(row["customer_key"])
                for row in conn.execute("SELECT customer_key, customer_id FROM dim_customer;").fetchall()
            }
            prod_map = {
                row["stock_code"]: int(row["product_key"])
                for row in conn.execute("SELECT product_key, stock_code FROM dim_product;").fetchall()
            }
            country_map = {
                row["country_name"]: int(row["country_key"])
                for row in conn.execute("SELECT country_key, country_name FROM dim_country;").fetchall()
            }

            fact_df = pd.DataFrame(
                {
                    "invoice_no": cleaned_df["InvoiceNo"],
                    "invoice_timestamp": cleaned_df["InvoiceDate"].dt.strftime("%Y-%m-%d %H:%M:%S"),
                    "date_key": cleaned_df["InvoiceDate"].dt.strftime("%Y%m%d").astype(int),
                    "customer_key": cleaned_df["CustomerID_clean"].map(cust_map).astype(int),
                    "product_key": cleaned_df["StockCode"].map(prod_map).astype(int),
                    "country_key": cleaned_df["Country"].map(country_map).astype(int),
                    "quantity": cleaned_df["Quantity"].astype(int),
                    "unit_price": cleaned_df["UnitPrice"].astype(float),
                    "line_total": cleaned_df["line_total"].astype(float),
                    "is_cancellation": cleaned_df["is_cancellation"].astype(int),
                    "is_return": cleaned_df["is_return"].astype(int),
                }
            )

            conn.executemany(
                """
                INSERT INTO fact_sales (
                    invoice_no, invoice_timestamp, date_key, customer_key,
                    product_key, country_key, quantity, unit_price,
                    line_total, is_cancellation, is_return
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                list(fact_df.itertuples(index=False, name=None)),
            )

            conn.execute(
                """
                INSERT INTO etl_metadata (
                    executed_at, raw_rows, duplicates_removed, invalid_rows_removed,
                    missing_customer_id_rows, return_rows_preserved, loaded_fact_rows
                ) VALUES (?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    now_utc,
                    stats.raw_rows,
                    stats.duplicates_removed,
                    stats.invalid_rows_removed,
                    stats.missing_customer_id_rows,
                    stats.return_rows_preserved,
                    len(fact_df),
                ),
            )

    integrity = verify_database_integrity(db_path)
    return {
        "cleaning_stats": asdict(stats),
        "integrity_check": integrity.integrity_check,
        "foreign_key_violations": integrity.foreign_key_violations,
        "table_counts": integrity.table_counts,
    }


def run_etl_pipeline(
    source_path: Path | str = RAW_XLSX_PATH,
    db_path: Path | str = DB_PATH,
) -> dict[str, Any]:
    """Execute full Extract-Transform-Load pipeline from raw workbook to star-schema DB."""
    raw_df = load_raw_retail_data(source_path)
    cleaned_df, stats = clean_retail_transactions(raw_df)
    return load_star_schema(db_path=db_path, cleaned_df=cleaned_df, stats=stats)
