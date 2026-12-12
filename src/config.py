"""Configuration constants, paths, and dataset metadata for SalesIQ."""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
RAW_XLSX_PATH = RAW_DATA_DIR / "Online Retail.xlsx"
DB_PATH = DATA_DIR / "sales_analytics.db"


def get_db_path() -> Path:
    """Return the active SQLite database path, allowing runtime override via env var."""
    override = os.environ.get("SALESIQ_DB_PATH", "").strip()
    return Path(override) if override else DB_PATH

SQL_DIR = BASE_DIR / "sql"
SCHEMA_SQL_PATH = SQL_DIR / "schema.sql"
QUERIES_DIR = SQL_DIR / "analytics_queries"

REPORTS_DIR = BASE_DIR / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"
BI_SUMMARY_PATH = REPORTS_DIR / "bi_summary.json"

UCI_DATASET_URL = "https://archive.ics.uci.edu/static/public/352/online+retail.zip"
DATASET_ATTRIBUTION = (
    "UCI Machine Learning Repository — Online Retail Dataset (ID 352), "
    "Daqing Chen (2015), Creative Commons Attribution 4.0 (CC BY 4.0)."
)

REQUIRED_RAW_COLUMNS: tuple[str, ...] = (
    "InvoiceNo",
    "StockCode",
    "Description",
    "Quantity",
    "InvoiceDate",
    "UnitPrice",
    "CustomerID",
    "Country",
)

NON_PRODUCT_STOCK_CODES: frozenset[str] = frozenset(
    {
        "POST",
        "D",
        "DOT",
        "M",
        "BANK CHARGES",
        "CRUK",
        "C2",
        "S",
        "AMAZONFEE",
        "B",
        "PADS",
    }
)
