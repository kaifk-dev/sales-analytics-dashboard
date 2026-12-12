"""Synthetic multi-month retail fixture and temporary star-schema SQLite DB."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from src.data_loader import clean_retail_transactions
from src.etl import load_star_schema


@pytest.fixture
def sample_raw_retail_df() -> pd.DataFrame:
    rows = [
        # Valid registered customer 1001 across Jan & Feb
        {"InvoiceNo": "500001", "StockCode": "SKU01", "Description": "BLUE LANTERN", "Quantity": 4, "InvoiceDate": "2011-01-10 10:00:00", "UnitPrice": 10.0, "CustomerID": 1001.0, "Country": "United Kingdom"},
        {"InvoiceNo": "500002", "StockCode": "SKU02", "Description": "CERAMIC MUG", "Quantity": 2, "InvoiceDate": "2011-02-12 11:30:00", "UnitPrice": 15.0, "CustomerID": 1001.0, "Country": "United Kingdom"},
        # Exact duplicate row (must be removed)
        {"InvoiceNo": "500002", "StockCode": "SKU02", "Description": "CERAMIC MUG", "Quantity": 2, "InvoiceDate": "2011-02-12 11:30:00", "UnitPrice": 15.0, "CustomerID": 1001.0, "Country": "United Kingdom"},
        # Cancellation / return for customer 1001 (must be preserved for Net Revenue)
        {"InvoiceNo": "C500003", "StockCode": "SKU01", "Description": "BLUE LANTERN", "Quantity": -1, "InvoiceDate": "2011-02-14 09:15:00", "UnitPrice": 10.0, "CustomerID": 1001.0, "Country": "United Kingdom"},
        # Additional customers across multiple countries for RFM quartiles & geographic tests
        {"InvoiceNo": "500004", "StockCode": "SKU03", "Description": "GLASS VASE", "Quantity": 10, "InvoiceDate": "2011-01-20 14:00:00", "UnitPrice": 12.0, "CustomerID": 1002.0, "Country": "France"},
        {"InvoiceNo": "500005", "StockCode": "SKU01", "Description": "BLUE LANTERN", "Quantity": 5, "InvoiceDate": "2011-02-22 16:00:00", "UnitPrice": 10.0, "CustomerID": 1002.0, "Country": "France"},
        {"InvoiceNo": "500006", "StockCode": "SKU04", "Description": "WOODEN FRAME", "Quantity": 3, "InvoiceDate": "2011-01-25 12:00:00", "UnitPrice": 20.0, "CustomerID": 1003.0, "Country": "Germany"},
        {"InvoiceNo": "500007", "StockCode": "SKU02", "Description": "CERAMIC MUG", "Quantity": 1, "InvoiceDate": "2011-02-05 15:00:00", "UnitPrice": 15.0, "CustomerID": 1004.0, "Country": "EIRE"},
        # Missing CustomerID (guest order)
        {"InvoiceNo": "500008", "StockCode": "SKU03", "Description": "GLASS VASE", "Quantity": 2, "InvoiceDate": "2011-02-18 17:00:00", "UnitPrice": 12.0, "CustomerID": None, "Country": "United Kingdom"},
        # Invalid zero price (must be removed)
        {"InvoiceNo": "500009", "StockCode": "SKU01", "Description": "BLUE LANTERN", "Quantity": 1, "InvoiceDate": "2011-02-19 17:00:00", "UnitPrice": 0.0, "CustomerID": 1004.0, "Country": "EIRE"},
    ]
    return pd.DataFrame(rows)


@pytest.fixture
def temp_star_db(tmp_path: Path, sample_raw_retail_df: pd.DataFrame) -> Path:
    db_file = tmp_path / "test_sales.db"
    cleaned, stats = clean_retail_transactions(sample_raw_retail_df)
    load_star_schema(db_file, cleaned, stats)
    return db_file
