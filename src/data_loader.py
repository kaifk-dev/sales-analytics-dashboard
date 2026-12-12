"""Raw dataset ingestion, schema validation, and transparent data cleaning."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from src.config import NON_PRODUCT_STOCK_CODES, RAW_XLSX_PATH, REQUIRED_RAW_COLUMNS


class RawDatasetError(ValueError):
    """Raised when the raw retail dataset fails loading or schema validation."""


@dataclass(frozen=True)
class CleaningStats:
    """Audit metrics documenting every cleaning decision in the ETL pipeline."""

    raw_rows: int
    duplicates_removed: int
    invalid_rows_removed: int
    missing_customer_id_rows: int
    cancellation_rows_preserved: int
    return_rows_preserved: int
    cleaned_rows: int


def load_raw_retail_data(path: Path | str = RAW_XLSX_PATH) -> pd.DataFrame:
    """Load raw UCI Online Retail Excel or CSV file and verify required columns."""
    source = Path(path)
    if not source.exists():
        raise FileNotFoundError(
            f"Raw dataset not found at {source}. Run `python scripts/download_data.py` first."
        )

    if source.suffix.lower() in {".xlsx", ".xls"}:
        df = pd.read_excel(source, engine="openpyxl")
    else:
        df = pd.read_csv(source)

    if df.empty:
        raise RawDatasetError("Loaded raw dataset contains 0 rows.")

    missing = [col for col in REQUIRED_RAW_COLUMNS if col not in df.columns]
    if missing:
        raise RawDatasetError(f"Dataset missing required column(s): {', '.join(missing)}.")

    return df


def _format_customer_id(val: object) -> str:
    """Normalize numeric/string CustomerID to integer-like string or `'UNKNOWN'`."""
    if pd.isna(val):
        return "UNKNOWN"
    raw_str = str(val).strip()
    if not raw_str or raw_str.lower() in {"nan", "none", ""}:
        return "UNKNOWN"
    try:
        return str(int(float(raw_str)))
    except ValueError:
        return raw_str


def clean_retail_transactions(df: pd.DataFrame) -> tuple[pd.DataFrame, CleaningStats]:
    """Validate and clean raw e-commerce rows while preserving legitimate returns."""
    missing = [col for col in REQUIRED_RAW_COLUMNS if col not in df.columns]
    if missing:
        raise RawDatasetError(f"Dataset missing required column(s): {', '.join(missing)}.")

    raw_rows = len(df)
    work = df.loc[:, list(REQUIRED_RAW_COLUMNS)].copy()

    # Drop exact duplicate lines present in the raw UCI ledger
    work = work.drop_duplicates().reset_index(drop=True)
    duplicates_removed = raw_rows - len(work)

    # Coerce types safely
    work["InvoiceNo"] = work["InvoiceNo"].astype(str).str.strip()
    work["StockCode"] = work["StockCode"].astype(str).str.strip()
    work["Description"] = (
        work["Description"]
        .fillna("Unspecified Item")
        .astype(str)
        .str.strip()
        .replace("", "Unspecified Item")
    )
    work["Country"] = (
        work["Country"]
        .fillna("Unspecified")
        .astype(str)
        .str.strip()
        .replace("", "Unspecified")
    )
    work["Quantity"] = pd.to_numeric(work["Quantity"], errors="coerce")
    work["UnitPrice"] = pd.to_numeric(work["UnitPrice"], errors="coerce")
    work["InvoiceDate"] = pd.to_datetime(work["InvoiceDate"], errors="coerce")

    # Exclude structurally invalid records: missing keys/dates, zero qty, or non-positive unit prices
    valid_mask = (
        work["InvoiceNo"].ne("")
        & work["InvoiceNo"].str.lower().ne("nan")
        & work["StockCode"].ne("")
        & work["StockCode"].str.lower().ne("nan")
        & work["InvoiceDate"].notna()
        & work["Quantity"].notna()
        & work["Quantity"].ne(0)
        & work["UnitPrice"].notna()
        & (work["UnitPrice"] > 0)
    )
    invalid_rows_removed = int((~valid_mask).sum())
    cleaned = work.loc[valid_mask].copy().reset_index(drop=True)

    cleaned["Quantity"] = cleaned["Quantity"].astype(int)
    cleaned["UnitPrice"] = cleaned["UnitPrice"].astype(float)
    cleaned["CustomerID_clean"] = cleaned["CustomerID"].map(_format_customer_id)
    cleaned["is_registered"] = (cleaned["CustomerID_clean"] != "UNKNOWN").astype(int)
    cleaned["is_cancellation"] = cleaned["InvoiceNo"].str.upper().str.startswith("C").astype(int)
    cleaned["is_return"] = (cleaned["Quantity"] < 0).astype(int)
    cleaned["is_non_product_fee"] = (
        cleaned["StockCode"].str.upper().isin(NON_PRODUCT_STOCK_CODES).astype(int)
    )
    cleaned["line_total"] = (cleaned["Quantity"] * cleaned["UnitPrice"]).round(4)

    missing_customer_id_rows = int((cleaned["is_registered"] == 0).sum())
    cancellation_rows_preserved = int((cleaned["is_cancellation"] == 1).sum())
    return_rows_preserved = int((cleaned["is_return"] == 1).sum())

    stats = CleaningStats(
        raw_rows=raw_rows,
        duplicates_removed=duplicates_removed,
        invalid_rows_removed=invalid_rows_removed,
        missing_customer_id_rows=missing_customer_id_rows,
        cancellation_rows_preserved=cancellation_rows_preserved,
        return_rows_preserved=return_rows_preserved,
        cleaned_rows=len(cleaned),
    )
    return cleaned, stats
