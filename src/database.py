"""SQLite relational database connections, integrity checks, and read-only SQL runner."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import sqlite3

import pandas as pd
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

from src.config import DB_PATH, SCHEMA_SQL_PATH

_FORBIDDEN_SQL_PATTERN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|TRUNCATE|ATTACH|DETACH|PRAGMA|VACUUM)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class DatabaseIntegrityReport:
    """Integrity verification summary for the star-schema SQLite database."""

    integrity_check: str
    foreign_key_violations: int
    table_counts: dict[str, int]


def get_connection(db_path: Path | str = DB_PATH, read_only: bool = False) -> sqlite3.Connection:
    """Open a SQLite connection with foreign keys enabled and optional read-only lock."""
    target = Path(db_path)
    if read_only:
        if not target.exists():
            raise FileNotFoundError(
                f"Analytical database not found at {target}. Run `python scripts/build_database.py`."
            )
        uri = f"{target.resolve().as_uri()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True)
        conn.execute("PRAGMA query_only = ON;")
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(target))
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.row_factory = sqlite3.Row
    return conn


def get_sqlalchemy_engine(db_path: Path | str = DB_PATH) -> Engine:
    """Return a SQLAlchemy Engine bound to the SQLite database."""
    target = Path(db_path).resolve()
    return create_engine(f"sqlite:///{target.as_posix()}", future=True)


def init_schema(conn: sqlite3.Connection, schema_path: Path | str = SCHEMA_SQL_PATH) -> None:
    """Execute DDL statements from `sql/schema.sql`."""
    ddl = Path(schema_path).read_text(encoding="utf-8")
    conn.executescript(ddl)


def validate_read_only_sql(sql_text: str) -> str:
    """Ensure SQL text is a single read-only SELECT or WITH query."""
    cleaned = sql_text.strip()
    if not cleaned:
        raise ValueError("SQL query must not be empty.")
    # Strip trailing semicolon cleanly, disallow multiple statements
    no_trailing = cleaned.rstrip(";").strip()
    if ";" in no_trailing:
        raise ValueError("Multiple SQL statements are not allowed in the read-only explorer.")

    # Ignore leading SQL line comments when checking leading keyword
    lines = [
        line.strip()
        for line in no_trailing.splitlines()
        if line.strip() and not line.strip().startswith("--")
    ]
    if not lines:
        raise ValueError("SQL query contains only comments.")

    first_word = lines[0].split()[0].upper()
    if first_word not in {"SELECT", "WITH"}:
        raise ValueError("Only read-only SELECT or WITH queries are permitted.")
    if _FORBIDDEN_SQL_PATTERN.search(no_trailing):
        raise ValueError("Mutating or administrative SQL keywords are blocked in read-only mode.")
    return no_trailing


def run_read_only_query(db_path: Path | str, sql_text: str, params: tuple = ()) -> pd.DataFrame:
    """Execute a validated read-only SQL query and return a DataFrame."""
    safe_sql = validate_read_only_sql(sql_text)
    with get_connection(db_path, read_only=True) as conn:
        return pd.read_sql_query(safe_sql, conn, params=params)


def verify_database_integrity(db_path: Path | str = DB_PATH) -> DatabaseIntegrityReport:
    """Verify SQLite integrity, foreign-key consistency, and star-schema row counts."""
    tables = ("dim_customer", "dim_product", "dim_date", "dim_country", "fact_sales", "etl_metadata")
    with get_connection(db_path, read_only=True) as conn:
        integrity = conn.execute("PRAGMA integrity_check;").fetchone()[0]
        fk_violations = len(conn.execute("PRAGMA foreign_key_check;").fetchall())
        counts = {
            tbl: int(conn.execute(f"SELECT COUNT(*) FROM {tbl};").fetchone()[0])
            for tbl in tables
        }
    return DatabaseIntegrityReport(
        integrity_check=str(integrity),
        foreign_key_violations=fk_violations,
        table_counts=counts,
    )
