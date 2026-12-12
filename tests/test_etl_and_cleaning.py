"""Unit tests for data cleaning, star-schema integrity, and ETL idempotency."""

from pathlib import Path

import pandas as pd
import pytest

from src.data_loader import RawDatasetError, clean_retail_transactions
from src.database import verify_database_integrity
from src.etl import load_star_schema


def test_clean_retail_transactions_audit_counts(sample_raw_retail_df: pd.DataFrame) -> None:
    cleaned, stats = clean_retail_transactions(sample_raw_retail_df)

    assert stats.raw_rows == 10
    assert stats.duplicates_removed == 1
    assert stats.invalid_rows_removed == 1
    assert stats.missing_customer_id_rows == 1
    assert stats.cancellation_rows_preserved == 1
    assert stats.return_rows_preserved == 1
    assert stats.cleaned_rows == 8
    assert "UNKNOWN" in set(cleaned["CustomerID_clean"])


def test_missing_schema_column_raises(sample_raw_retail_df: pd.DataFrame) -> None:
    broken = sample_raw_retail_df.drop(columns=["UnitPrice"])
    with pytest.raises(RawDatasetError, match="UnitPrice"):
        clean_retail_transactions(broken)


def test_etl_idempotency_and_foreign_key_integrity(
    tmp_path: Path,
    sample_raw_retail_df: pd.DataFrame,
) -> None:
    db_file = tmp_path / "idempotent.db"
    cleaned, stats = clean_retail_transactions(sample_raw_retail_df)

    first = load_star_schema(db_file, cleaned, stats)
    second = load_star_schema(db_file, cleaned, stats)

    assert first["integrity_check"] == "ok"
    assert first["foreign_key_violations"] == 0
    assert first["table_counts"] == second["table_counts"]

    integrity = verify_database_integrity(db_file)
    assert integrity.table_counts["fact_sales"] == 8
    assert integrity.table_counts["dim_customer"] == 5
