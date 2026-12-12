"""Tests for filtering, KPIs, Pareto calculations, and RFM segmentation."""

from pathlib import Path

import pytest

from src.analytics import (
    compute_executive_kpis,
    compute_monthly_summary,
    compute_product_pareto,
    load_filtered_fact_sales,
)
from src.customer_segmentation import compute_rfm_segments, summarize_rfm_segments


def test_filters_monthly_pareto_and_rfm(temp_star_db: Path) -> None:
    all_df = load_filtered_fact_sales(db_path=temp_star_db)
    kpis = compute_executive_kpis(all_df)
    # Gross: 40+30+120+50+60+15+24 = 339; Return: -10; Net: 329
    assert kpis["gross_revenue"] == pytest.approx(339.0)
    assert kpis["net_revenue"] == pytest.approx(329.0)
    assert kpis["return_value"] == pytest.approx(10.0)

    # Filter by country
    fr_df = load_filtered_fact_sales(db_path=temp_star_db, countries=["France"])
    assert set(fr_df["country_name"].unique()) == {"France"}

    # Monthly summary
    monthly = compute_monthly_summary(all_df)
    assert list(monthly["year_month"]) == ["2011-01", "2011-02"]

    # Pareto ends at 100%
    pareto = compute_product_pareto(all_df)
    assert float(pareto.iloc[-1]["cumulative_pct"]) == pytest.approx(100.0)

    # RFM segmentation
    rfm = compute_rfm_segments(all_df)
    assert len(rfm) == 4
    assert rfm["r_score"].between(1, 4).all()
    summary = summarize_rfm_segments(rfm)
    assert int(summary["customer_count"].sum()) == 4
