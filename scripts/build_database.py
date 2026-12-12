"""CLI script to build the star-schema SQLite database and cross-check SQL vs Pandas."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from scripts.download_data import download_uci_online_retail
from src.analytics import (
    compute_executive_kpis,
    discover_sql_queries,
    execute_named_query,
    load_filtered_fact_sales,
)
from src.config import BI_SUMMARY_PATH, DB_PATH, RAW_XLSX_PATH
from src.etl import run_etl_pipeline


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build and verify the SalesIQ SQLite star schema.")
    parser.add_argument("--download", action="store_true", help="Download raw dataset if missing.")
    args = parser.parse_args(argv)

    if args.download or not RAW_XLSX_PATH.exists():
        download_uci_online_retail(destination=RAW_XLSX_PATH)

    print("Running ETL pipeline...")
    etl_report = run_etl_pipeline(source_path=RAW_XLSX_PATH, db_path=DB_PATH)
    print("ETL complete:", json.dumps(etl_report, indent=2))

    assert etl_report["integrity_check"] == "ok"
    assert etl_report["foreign_key_violations"] == 0

    # Execute all 15 SQL queries & cross-check key KPIs against Pandas
    queries = discover_sql_queries()
    print(f"Executing {len(queries)} analytical SQL queries...")
    sql_outputs: dict[str, list[dict]] = {}
    for spec in queries:
        df_res = execute_named_query(spec.filename, db_path=DB_PATH)
        sql_outputs[spec.filename] = df_res.head(5).to_dict(orient="records")
        print(f"  {spec.filename:38s} -> {len(df_res):5d} row(s)")

    all_sales = load_filtered_fact_sales(db_path=DB_PATH)
    pandas_kpis = compute_executive_kpis(all_sales)
    sql_rev = sql_outputs["01_gross_and_net_revenue.sql"][0]
    assert abs(sql_rev["net_revenue"] - pandas_kpis["net_revenue"]) < 0.05
    assert abs(sql_rev["gross_revenue"] - pandas_kpis["gross_revenue"]) < 0.05

    BI_SUMMARY_PATH.parent.mkdir(parents=True, exist_ok=True)
    summary_payload = {
        "etl": etl_report,
        "kpis": pandas_kpis,
        "sql_query_count": len(queries),
        "sample_query_outputs": sql_outputs,
    }
    BI_SUMMARY_PATH.write_text(json.dumps(summary_payload, indent=2), encoding="utf-8")
    print("SQL vs Pandas cross-check passed. Saved summary to", BI_SUMMARY_PATH)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
