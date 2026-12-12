"""SQL query registry, filtered OLAP queries, and KPI computation helpers."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from src.config import DB_PATH, QUERIES_DIR
from src.database import get_connection, run_read_only_query


@dataclass(frozen=True)
class SQLQuerySpec:
    """Represents one predefined analytical SQL file."""

    filename: str
    title: str
    business_purpose: str
    sql: str


def discover_sql_queries(queries_dir: Path = QUERIES_DIR) -> list[SQLQuerySpec]:
    """Load all analytical `.sql` files and extract their business purpose headers."""
    specs: list[SQLQuerySpec] = []
    for sql_file in sorted(queries_dir.glob("*.sql")):
        raw_text = sql_file.read_text(encoding="utf-8").strip()
        purpose = ""
        for line in raw_text.splitlines():
            if line.strip().startswith("-- Business Purpose:"):
                purpose = line.split(":", 1)[1].strip()
                break
        title = sql_file.stem.split("_", 1)[1].replace("_", " ").title() if "_" in sql_file.stem else sql_file.stem
        specs.append(
            SQLQuerySpec(
                filename=sql_file.name,
                title=f"{sql_file.stem[:2]}. {title}",
                business_purpose=purpose or "Analytical SQL query against the star schema.",
                sql=raw_text,
            )
        )
    return specs


def execute_named_query(filename: str, db_path: Path | str = DB_PATH, queries_dir: Path = QUERIES_DIR) -> pd.DataFrame:
    """Execute a predefined SQL query file by filename using read-only DB access."""
    target = queries_dir / filename
    if not target.exists():
        raise FileNotFoundError(f"SQL query file not found: {target}")
    return run_read_only_query(db_path, target.read_text(encoding="utf-8"))


def get_filter_metadata(db_path: Path | str = DB_PATH) -> dict[str, Any]:
    """Retrieve available date bounds, countries, and ETL metadata for dashboard filters."""
    with get_connection(db_path, read_only=True) as conn:
        date_bounds = conn.execute("SELECT MIN(full_date) AS min_d, MAX(full_date) AS max_d FROM dim_date;").fetchone()
        countries = [
            row["country_name"]
            for row in conn.execute("SELECT country_name FROM dim_country ORDER BY country_name;").fetchall()
        ]
        etl_row = conn.execute("SELECT * FROM etl_metadata ORDER BY run_id DESC LIMIT 1;").fetchone()

    return {
        "min_date": str(date_bounds["min_d"]),
        "max_date": str(date_bounds["max_d"]),
        "countries": countries,
        "etl_metadata": dict(etl_row) if etl_row else {},
    }


def load_filtered_fact_sales(
    db_path: Path | str = DB_PATH,
    start_date: str | None = None,
    end_date: str | None = None,
    countries: list[str] | None = None,
    product_query: str | None = None,
) -> pd.DataFrame:
    """Query joined star-schema transactions matching interactive dashboard filters."""
    clauses: list[str] = ["1 = 1"]
    params: list[Any] = []

    if start_date:
        clauses.append("d.full_date >= ?")
        params.append(start_date)
    if end_date:
        clauses.append("d.full_date <= ?")
        params.append(end_date)
    if countries:
        placeholders = ", ".join(["?"] * len(countries))
        clauses.append(f"co.country_name IN ({placeholders})")
        params.extend(countries)
    if product_query and product_query.strip():
        like_term = f"%{product_query.strip().lower()}%"
        clauses.append("(LOWER(p.description) LIKE ? OR LOWER(p.stock_code) LIKE ?)")
        params.extend([like_term, like_term])

    sql = f"""
    SELECT
        f.sales_key,
        f.invoice_no,
        f.invoice_timestamp,
        d.full_date,
        d.year_month,
        d.day_name,
        d.is_weekend,
        c.customer_id,
        c.is_registered,
        p.stock_code,
        p.description,
        p.is_non_product_fee,
        co.country_name,
        f.quantity,
        f.unit_price,
        f.line_total,
        f.is_cancellation,
        f.is_return
    FROM fact_sales f
    JOIN dim_date d ON f.date_key = d.date_key
    JOIN dim_customer c ON f.customer_key = c.customer_key
    JOIN dim_product p ON f.product_key = p.product_key
    JOIN dim_country co ON f.country_key = co.country_key
    WHERE {' AND '.join(clauses)};
    """
    return run_read_only_query(db_path, sql, params=tuple(params))


def compute_executive_kpis(sales_df: pd.DataFrame) -> dict[str, Any]:
    """Compute core revenue, order, customer, AOV, and return KPIs from a sales slice."""
    if sales_df.empty:
        return {
            "gross_revenue": 0.0,
            "net_revenue": 0.0,
            "return_value": 0.0,
            "completed_orders": 0,
            "cancelled_orders": 0,
            "unique_customers": 0,
            "repeat_customers": 0,
            "repeat_rate_pct": 0.0,
            "aov": 0.0,
            "return_line_rate_pct": 0.0,
        }

    non_return = sales_df[sales_df["is_return"] == 0]
    returns = sales_df[sales_df["is_return"] == 1]

    gross_rev = float(non_return["line_total"].sum())
    net_rev = float(sales_df["line_total"].sum())
    return_val = float(abs(returns["line_total"].sum()))

    completed_orders = int(non_return["invoice_no"].nunique())
    cancelled_orders = int(sales_df.loc[sales_df["is_cancellation"] == 1, "invoice_no"].nunique())
    aov = gross_rev / completed_orders if completed_orders > 0 else 0.0

    reg_sales = non_return[non_return["is_registered"] == 1]
    unique_cust = int(reg_sales["customer_id"].nunique())
    cust_orders = reg_sales.groupby("customer_id")["invoice_no"].nunique()
    repeat_cust = int((cust_orders >= 2).sum())
    repeat_rate = (repeat_cust / unique_cust) * 100.0 if unique_cust > 0 else 0.0

    return_rate = (len(returns) / len(sales_df)) * 100.0

    return {
        "gross_revenue": round(gross_rev, 2),
        "net_revenue": round(net_rev, 2),
        "return_value": round(return_val, 2),
        "completed_orders": completed_orders,
        "cancelled_orders": cancelled_orders,
        "unique_customers": unique_cust,
        "repeat_customers": repeat_cust,
        "repeat_rate_pct": round(repeat_rate, 2),
        "aov": round(aov, 2),
        "return_line_rate_pct": round(return_rate, 2),
    }


def compute_monthly_summary(sales_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate monthly gross revenue, net revenue, orders, returns, and MoM growth."""
    if sales_df.empty:
        return pd.DataFrame(
            columns=["year_month", "gross_revenue", "net_revenue", "completed_orders", "return_lines", "mom_growth_pct"]
        )

    monthly = (
        sales_df.assign(gross_part=sales_df["line_total"].where(sales_df["is_return"] == 0, 0.0))
        .groupby("year_month", as_index=False)
        .agg(
            gross_revenue=("gross_part", "sum"),
            net_revenue=("line_total", "sum"),
            return_lines=("is_return", "sum"),
            total_lines=("sales_key", "count"),
        )
        .sort_values("year_month")
        .reset_index(drop=True)
    )
    order_counts = (
        sales_df[sales_df["is_return"] == 0]
        .groupby("year_month")["invoice_no"]
        .nunique()
        .rename("completed_orders")
    )
    monthly = monthly.merge(order_counts, on="year_month", how="left").fillna({"completed_orders": 0})
    monthly["completed_orders"] = monthly["completed_orders"].astype(int)
    monthly["mom_growth_pct"] = monthly["net_revenue"].pct_change().mul(100.0).round(2)
    monthly["return_rate_pct"] = (monthly["return_lines"] / monthly["total_lines"] * 100.0).round(2)
    return monthly


def compute_product_pareto(sales_df: pd.DataFrame, top_n: int = 25) -> pd.DataFrame:
    """Compute product net revenue ranking and cumulative Pareto share."""
    phys = sales_df[sales_df["is_non_product_fee"] == 0]
    if phys.empty:
        return pd.DataFrame(columns=["stock_code", "description", "net_units", "net_revenue", "cumulative_pct"])

    agg = (
        phys.groupby(["stock_code", "description"], as_index=False)
        .agg(net_units=("quantity", "sum"), net_revenue=("line_total", "sum"))
        .sort_values("net_revenue", ascending=False)
        .reset_index(drop=True)
    )
    pos = agg[agg["net_revenue"] > 0].copy()
    total_rev = float(pos["net_revenue"].sum())
    if total_rev > 0:
        pos["revenue_pct"] = (pos["net_revenue"] / total_rev) * 100.0
        pos["cumulative_pct"] = pos["revenue_pct"].cumsum().round(2)
    else:
        pos["revenue_pct"] = 0.0
        pos["cumulative_pct"] = 0.0
    return pos.head(top_n)
