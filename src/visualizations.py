"""Interactive Plotly visualizations for the SalesIQ Streamlit dashboard."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots


def plot_monthly_revenue_trend(monthly_df: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=monthly_df["year_month"],
            y=monthly_df["gross_revenue"],
            mode="lines+markers",
            name="Gross Revenue",
            line={"color": "#94A3B8", "width": 2, "dash": "dot"},
        )
    )
    fig.add_trace(
        go.Scatter(
            x=monthly_df["year_month"],
            y=monthly_df["net_revenue"],
            mode="lines+markers",
            name="Net Revenue",
            line={"color": "#1D4ED8", "width": 3},
            fill="tozeroy",
            fillcolor="rgba(29, 78, 216, 0.10)",
        )
    )
    fig.update_layout(
        title="Monthly Gross vs Net Revenue Trend",
        xaxis_title="Month",
        yaxis_title="Revenue (£)",
        hovermode="x unified",
        height=360,
        margin={"l": 16, "r": 16, "t": 44, "b": 16},
    )
    return fig


def plot_daily_and_weekday_sales(sales_df: pd.DataFrame) -> tuple[go.Figure, go.Figure]:
    daily = (
        sales_df.groupby("full_date", as_index=False)["line_total"]
        .sum()
        .sort_values("full_date")
    )
    daily_fig = px.area(
        daily,
        x="full_date",
        y="line_total",
        title="Daily Net Revenue",
        labels={"full_date": "Date", "line_total": "Net Revenue (£)"},
    )
    daily_fig.update_traces(line_color="#0891B2")
    daily_fig.update_layout(height=320, margin={"l": 16, "r": 16, "t": 44, "b": 16})

    day_order = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    weekday = (
        sales_df.groupby("day_name", as_index=False)["line_total"]
        .sum()
    )
    weekday["day_name"] = pd.Categorical(weekday["day_name"], categories=day_order, ordered=True)
    weekday = weekday.sort_values("day_name")
    weekday_fig = px.bar(
        weekday,
        x="day_name",
        y="line_total",
        title="Net Revenue by Day of Week",
        labels={"day_name": "Day", "line_total": "Net Revenue (£)"},
        color_discrete_sequence=["#2563EB"],
    )
    weekday_fig.update_layout(height=320, margin={"l": 16, "r": 16, "t": 44, "b": 16})
    return daily_fig, weekday_fig


def plot_product_pareto(pareto_df: pd.DataFrame) -> go.Figure:
    top15 = pareto_df.head(15)
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(
            x=top15["description"].str.slice(0, 26),
            y=top15["net_revenue"],
            name="Net Revenue (£)",
            marker_color="#2563EB",
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=top15["description"].str.slice(0, 26),
            y=top15["cumulative_pct"],
            name="Cumulative Revenue (%)",
            mode="lines+markers",
            line={"color": "#EF4444", "width": 2.5},
        ),
        secondary_y=True,
    )
    fig.update_layout(
        title="Top 15 Products & Cumulative Pareto Revenue Share",
        xaxis_tickangle=-30,
        height=400,
        margin={"l": 16, "r": 16, "t": 48, "b": 60},
    )
    fig.update_yaxes(title_text="Net Revenue (£)", secondary_y=False)
    fig.update_yaxes(title_text="Cumulative %", secondary_y=True)
    return fig


def plot_country_choropleth_and_bar(sales_df: pd.DataFrame) -> tuple[go.Figure, go.Figure]:
    country_agg = (
        sales_df.groupby("country_name", as_index=False)
        .agg(net_revenue=("line_total", "sum"), orders=("invoice_no", "nunique"))
        .sort_values("net_revenue", ascending=False)
    )
    # Map dataset label 'EIRE' -> 'Ireland' for Plotly built-in country lookup
    geo_df = country_agg.copy()
    geo_df["iso_country"] = geo_df["country_name"].replace({"EIRE": "Ireland", "RSA": "South Africa"})

    map_fig = px.choropleth(
        geo_df,
        locations="iso_country",
        locationmode="country names",
        color="net_revenue",
        hover_name="country_name",
        hover_data={"orders": True, "net_revenue": ":.2f", "iso_country": False},
        color_continuous_scale="Blues",
        title="Geographic Net Revenue Distribution",
    )
    map_fig.update_layout(height=380, margin={"l": 8, "r": 8, "t": 44, "b": 8})

    top10 = country_agg.head(10).sort_values("net_revenue", ascending=True)
    bar_fig = px.bar(
        top10,
        x="net_revenue",
        y="country_name",
        orientation="h",
        title="Top 10 Markets by Net Revenue",
        labels={"net_revenue": "Net Revenue (£)", "country_name": "Country"},
        color_discrete_sequence=["#1D4ED8"],
    )
    bar_fig.update_layout(height=380, margin={"l": 16, "r": 16, "t": 44, "b": 16})
    return map_fig, bar_fig


def plot_rfm_segments(rfm_summary_df: pd.DataFrame) -> go.Figure:
    fig = px.bar(
        rfm_summary_df,
        x="rfm_segment",
        y="total_revenue",
        color="customer_count",
        text=rfm_summary_df["customer_count"].map(lambda c: f"{c:,} buyers"),
        color_continuous_scale="Teal",
        title="Customer RFM Segments — Revenue vs Buyer Count",
        labels={"rfm_segment": "RFM Segment", "total_revenue": "Segment Revenue (£)"},
    )
    fig.update_traces(textposition="outside")
    fig.update_layout(height=370, margin={"l": 16, "r": 16, "t": 44, "b": 16})
    return fig


def plot_returns_trend(monthly_df: pd.DataFrame) -> go.Figure:
    fig = px.bar(
        monthly_df,
        x="year_month",
        y="return_rate_pct",
        title="Monthly Return / Cancellation Line-Item Rate (%)",
        labels={"year_month": "Month", "return_rate_pct": "Return Rate (%)"},
        color_discrete_sequence=["#EF4444"],
    )
    fig.update_layout(height=330, margin={"l": 16, "r": 16, "t": 44, "b": 16})
    return fig
