"""Tests executing all 15 analytical SQL queries and verifying read-only guards."""

from pathlib import Path

import pytest

from src.analytics import (
    compute_executive_kpis,
    discover_sql_queries,
    execute_named_query,
    load_filtered_fact_sales,
)
from src.database import run_read_only_query


def test_all_15_analytical_queries_execute_and_match_pandas(temp_star_db: Path) -> None:
    queries = discover_sql_queries()
    assert len(queries) == 15

    outputs = {}
    for spec in queries:
        df = execute_named_query(spec.filename, db_path=temp_star_db)
        assert not df.empty, f"Query {spec.filename} returned empty result"
        outputs[spec.filename] = df

    # Cross-check SQL revenue & repeat rate against independent Pandas calculations
    sales_df = load_filtered_fact_sales(db_path=temp_star_db)
    kpis = compute_executive_kpis(sales_df)

    sql_rev = outputs["01_gross_and_net_revenue.sql"].iloc[0]
    assert float(sql_rev["gross_revenue"]) == pytest.approx(kpis["gross_revenue"])
    assert float(sql_rev["net_revenue"]) == pytest.approx(kpis["net_revenue"])

    sql_repeat = outputs["10_repeat_customer_rate.sql"].iloc[0]
    assert float(sql_repeat["repeat_customer_rate_pct"]) == pytest.approx(kpis["repeat_rate_pct"])


def test_read_only_sql_explorer_blocks_mutations(temp_star_db: Path) -> None:
    for unsafe_sql in [
        "DROP TABLE fact_sales;",
        "DELETE FROM fact_sales;",
        "INSERT INTO dim_country (country_name) VALUES ('Atlantis');",
        "SELECT 1; SELECT 2;",
        "",
    ]:
        with pytest.raises(ValueError):
            run_read_only_query(temp_star_db, unsafe_sql)
