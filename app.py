"""SalesIQ — E-Commerce Sales Analytics & Business Intelligence Dashboard."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from src.analytics import (
    compute_executive_kpis,
    compute_monthly_summary,
    compute_product_pareto,
    discover_sql_queries,
    get_filter_metadata,
    load_filtered_fact_sales,
)
from src.config import DATASET_ATTRIBUTION, get_db_path
from src.customer_segmentation import compute_rfm_segments, summarize_rfm_segments
from src.database import run_read_only_query
from src.visualizations import (
    plot_country_choropleth_and_bar,
    plot_daily_and_weekday_sales,
    plot_monthly_revenue_trend,
    plot_product_pareto,
    plot_returns_trend,
    plot_rfm_segments,
)

_DASHBOARD_CSS = """
<style>
.block-container {
    padding-top: 1.4rem;
    padding-bottom: 2.5rem;
    max-width: 1280px;
}
.historical-banner {
    padding: 0.7rem 1rem;
    border-radius: 10px;
    border-left: 4px solid #1D4ED8;
    background: #EFF6FF;
    color: #1E3A8A;
    font-size: 0.9rem;
    margin-bottom: 1rem;
}
</style>
"""


@st.cache_data(show_spinner="Loading database filter metadata...")
def _cached_metadata(db_path_str: str) -> dict:
    return get_filter_metadata(db_path_str)


@st.cache_data(show_spinner="Querying analytical star schema...")
def _cached_sales_slice(
    db_path_str: str,
    start_date: str,
    end_date: str,
    countries: tuple[str, ...],
    product_query: str,
) -> pd.DataFrame:
    return load_filtered_fact_sales(
        db_path=db_path_str,
        start_date=start_date,
        end_date=end_date,
        countries=list(countries) if countries else None,
        product_query=product_query or None,
    )


def _render_executive_tab(sales_df: pd.DataFrame, monthly_df: pd.DataFrame) -> None:
    st.subheader("Executive Overview (Historical Transactions)")
    kpis = compute_executive_kpis(sales_df)

    mom_delta = None
    if len(monthly_df) >= 2 and pd.notna(monthly_df.iloc[-1]["mom_growth_pct"]):
        mom_delta = f"{monthly_df.iloc[-1]['mom_growth_pct']:+.1f}% vs prior month"

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Net Revenue", f"£{kpis['net_revenue']:,.2f}", delta=mom_delta)
    c2.metric("Completed Orders", f"{kpis['completed_orders']:,}")
    c3.metric("Unique Registered Buyers", f"{kpis['unique_customers']:,}")
    c4.metric("Average Order Value", f"£{kpis['aov']:,.2f}")
    c5.metric("Repeat Customer Rate", f"{kpis['repeat_rate_pct']:.1f}%")

    st.plotly_chart(plot_monthly_revenue_trend(monthly_df), use_container_width=True)

    st.download_button(
        label="Download Monthly Summary CSV",
        data=monthly_df.to_csv(index=False),
        file_name="salesiq_monthly_summary.csv",
        mime="text/csv",
    )


def _render_sales_performance_tab(sales_df: pd.DataFrame, monthly_df: pd.DataFrame) -> None:
    st.subheader("Sales Performance & Seasonal Patterns")
    daily_fig, weekday_fig = plot_daily_and_weekday_sales(sales_df)
    col1, col2 = st.columns(2)
    with col1:
        st.plotly_chart(daily_fig, use_container_width=True)
    with col2:
        st.plotly_chart(weekday_fig, use_container_width=True)

    st.subheader("Monthly Period Comparison")
    st.dataframe(monthly_df, use_container_width=True, hide_index=True)


def _render_product_tab(sales_df: pd.DataFrame) -> None:
    st.subheader("Product Analytics & Pareto Contribution")
    pareto_df = compute_product_pareto(sales_df, top_n=25)
    if pareto_df.empty:
        st.info("No physical product transactions match the current filter selection.")
        return

    st.plotly_chart(plot_product_pareto(pareto_df), use_container_width=True)

    col_units, col_rev = st.columns(2)
    with col_units:
        top_units = (
            sales_df[sales_df["is_non_product_fee"] == 0]
            .groupby(["stock_code", "description"], as_index=False)["quantity"]
            .sum()
            .sort_values("quantity", ascending=False)
            .head(10)
        )
        st.markdown("**Top 10 Best-Selling Products (Net Units)**")
        st.dataframe(top_units, use_container_width=True, hide_index=True)
    with col_rev:
        st.markdown("**Top 10 Highest-Revenue Products (£)**")
        st.dataframe(
            pareto_df[["stock_code", "description", "net_units", "net_revenue", "cumulative_pct"]].head(10),
            use_container_width=True,
            hide_index=True,
        )


def _render_geographic_tab(sales_df: pd.DataFrame) -> None:
    st.subheader("Geographic Market Performance")
    map_fig, bar_fig = plot_country_choropleth_and_bar(sales_df)
    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(map_fig, use_container_width=True)
    with c2:
        st.plotly_chart(bar_fig, use_container_width=True)

    country_table = (
        sales_df.groupby("country_name", as_index=False)
        .agg(
            net_revenue=("line_total", "sum"),
            orders=("invoice_no", "nunique"),
            units=("quantity", "sum"),
        )
        .sort_values("net_revenue", ascending=False)
    )
    st.dataframe(country_table, use_container_width=True, hide_index=True)


def _render_customer_tab(sales_df: pd.DataFrame) -> None:
    st.subheader("Customer Analytics & RFM Segmentation")
    kpis = compute_executive_kpis(sales_df)
    c1, c2, c3 = st.columns(3)
    c1.metric("Unique Registered Buyers", f"{kpis['unique_customers']:,}")
    c2.metric("Repeat Buyers (2+ Orders)", f"{kpis['repeat_customers']:,}")
    c3.metric("Repeat Buyer Rate", f"{kpis['repeat_rate_pct']:.1f}%")

    rfm_df = compute_rfm_segments(sales_df)
    if rfm_df.empty:
        st.info("Not enough registered customer transactions in the current filter slice for RFM segmentation.")
        return

    rfm_summary = summarize_rfm_segments(rfm_df)
    col_chart, col_freq = st.columns(2)
    with col_chart:
        st.plotly_chart(plot_rfm_segments(rfm_summary), use_container_width=True)
    with col_freq:
        freq_fig = px.histogram(
            rfm_df[rfm_df["frequency"] <= 20],
            x="frequency",
            nbins=20,
            title="Purchase Frequency Distribution (<=20 Orders)",
            labels={"frequency": "Completed Orders per Customer"},
            color_discrete_sequence=["#0891B2"],
        )
        freq_fig.update_layout(height=370, margin={"l": 16, "r": 16, "t": 44, "b": 16})
        st.plotly_chart(freq_fig, use_container_width=True)

    st.dataframe(rfm_summary, use_container_width=True, hide_index=True)
    st.download_button(
        label="Download RFM Customer Segments CSV",
        data=rfm_df.to_csv(index=False),
        file_name="salesiq_rfm_segments.csv",
        mime="text/csv",
    )


def _render_returns_tab(sales_df: pd.DataFrame, monthly_df: pd.DataFrame) -> None:
    st.subheader("Returns, Cancellations & Gross vs Net Revenue")
    kpis = compute_executive_kpis(sales_df)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Gross Revenue", f"£{kpis['gross_revenue']:,.2f}")
    c2.metric("Return / Credit Value", f"-£{kpis['return_value']:,.2f}")
    c3.metric("Net Revenue", f"£{kpis['net_revenue']:,.2f}")
    c4.metric("Cancelled Invoices", f"{kpis['cancelled_orders']:,}")

    st.plotly_chart(plot_returns_trend(monthly_df), use_container_width=True)


def _render_sql_explorer_tab() -> None:
    st.subheader("Read-Only SQL Query Explorer")
    st.caption(
        "Inspect and execute the 15 predefined analytical queries or write your own read-only `SELECT` / `WITH` query."
    )
    queries = discover_sql_queries()
    spec_map = {q.title: q for q in queries}

    chosen_title = st.selectbox("Select Analytical Query", options=list(spec_map.keys()))
    active_spec = spec_map[chosen_title]
    st.info(f"**Business Purpose:** {active_spec.business_purpose}")

    sql_input = st.text_area("SQL Query (Read-Only)", value=active_spec.sql, height=210)
    if st.button("Execute SQL Query", type="primary"):
        try:
            res_df = run_read_only_query(get_db_path(), sql_input)
            st.success(f"Returned {len(res_df):,} row(s).")
            st.dataframe(res_df, use_container_width=True, hide_index=True)
            st.download_button(
                label="Export Query Results CSV",
                data=res_df.to_csv(index=False),
                file_name="salesiq_sql_result.csv",
                mime="text/csv",
            )
        except Exception as exc:
            st.error(f"Query rejected or failed: {exc}")


def _render_data_quality_tab(meta: dict) -> None:
    st.subheader("Data Quality, Cleaning Audit & Methodology")
    etl = meta.get("etl_metadata", {})
    if etl:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Raw Workbook Rows", f"{etl.get('raw_rows', 0):,}")
        c2.metric("Duplicates Removed", f"{etl.get('duplicates_removed', 0):,}")
        c3.metric("Invalid Qty/Price Removed", f"{etl.get('invalid_rows_removed', 0):,}")
        c4.metric("Loaded Fact Rows", f"{etl.get('loaded_fact_rows', 0):,}")

    st.markdown(
        f"""
        - **Dataset Attribution:** {DATASET_ATTRIBUTION}
        - **Historical Coverage:** `{meta['min_date']}` to `{meta['max_date']}` (all figures reflect this historical period).
        - **Missing `CustomerID` Rows:** `{etl.get('missing_customer_id_rows', 0):,}` guest transactions are mapped to `customer_id = 'UNKNOWN'` (`is_registered = 0`) so total revenue remains accurate while customer-level RFM and repeat-rate calculations filter `is_registered = 1`.
        - **Returns & Cancellations Preserved:** `{etl.get('return_rows_preserved', 0):,}` return/credit lines (`Quantity < 0`) are preserved to compute accurate Net Revenue (`Gross Revenue - Returns`).
        - **Limitations:** The UCI Online Retail dataset does not contain product unit cost (`COGS`), so SalesIQ strictly reports revenue and order metrics without fabricating profit margins.
        """
    )


def main() -> None:
    st.set_page_config(
        page_title="SalesIQ — E-Commerce Sales Analytics",
        page_icon="📈",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.markdown(_DASHBOARD_CSS, unsafe_allow_html=True)

    db_path_str = str(get_db_path())

    try:
        meta = _cached_metadata(db_path_str)
    except Exception as exc:
        st.error(
            f"Database initialization error: {exc}. Run `python scripts/build_database.py --download` first."
        )
        st.stop()

    min_dt = pd.to_datetime(meta["min_date"]).date()
    max_dt = pd.to_datetime(meta["max_date"]).date()

    with st.sidebar:
        st.header("SalesIQ Filters")
        date_range = st.date_input(
            "Historical Date Range",
            value=(min_dt, max_dt),
            min_value=min_dt,
            max_value=max_dt,
        )
        if isinstance(date_range, tuple) and len(date_range) == 2:
            start_str, end_str = date_range[0].isoformat(), date_range[1].isoformat()
        else:
            start_str, end_str = meta["min_date"], meta["max_date"]

        selected_countries = st.multiselect(
            "Filter Countries (leave blank for all)",
            options=meta["countries"],
            default=[],
        )
        product_search = st.text_input(
            "Product Search (Description or StockCode)",
            value="",
            placeholder="e.g. LANTERN or 85123A",
        )
        st.divider()
        st.caption(f"Historical Period: {meta['min_date']} to {meta['max_date']}")

    sales_df = _cached_sales_slice(
        db_path_str=db_path_str,
        start_date=start_str,
        end_date=end_str,
        countries=tuple(selected_countries),
        product_query=product_search,
    )

    st.title("📈 SalesIQ — E-Commerce Sales Analytics & BI Platform")
    st.markdown(
        f'<div class="historical-banner">'
        f"<strong>Historical Dataset Scope:</strong> Displaying transactions from <code>{meta['min_date']}</code> to "
        f"<code>{meta['max_date']}</code> (UCI Online Retail, CC BY 4.0)."
        f"</div>",
        unsafe_allow_html=True,
    )

    if sales_df.empty:
        st.warning("No transactions match the active date, country, or product filters.")
        return

    monthly_df = compute_monthly_summary(sales_df)

    (
        tab_exec,
        tab_sales,
        tab_prod,
        tab_geo,
        tab_cust,
        tab_ret,
        tab_sql,
        tab_dq,
    ) = st.tabs(
        [
            "Executive Overview",
            "Sales Performance",
            "Product Analytics",
            "Geographic Analytics",
            "Customer Analytics",
            "Returns & Cancellations",
            "SQL Query Explorer",
            "Data Quality",
        ]
    )

    with tab_exec:
        _render_executive_tab(sales_df, monthly_df)
    with tab_sales:
        _render_sales_performance_tab(sales_df, monthly_df)
    with tab_prod:
        _render_product_tab(sales_df)
    with tab_geo:
        _render_geographic_tab(sales_df)
    with tab_cust:
        _render_customer_tab(sales_df)
    with tab_ret:
        _render_returns_tab(sales_df, monthly_df)
    with tab_sql:
        _render_sql_explorer_tab()
    with tab_dq:
        _render_data_quality_tab(meta)


if __name__ == "__main__":
    main()
