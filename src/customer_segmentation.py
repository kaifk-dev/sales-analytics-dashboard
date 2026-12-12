"""Customer RFM (Recency, Frequency, Monetary) segmentation engine."""

from __future__ import annotations

import pandas as pd


def _assign_quartile_scores(series: pd.Series, ascending: bool = True) -> pd.Series:
    """Assign 1..4 scores robustly using rank-based quartiles (safe on tied values)."""
    ranked = series.rank(method="first", ascending=ascending)
    return pd.qcut(ranked, q=4, labels=[1, 2, 3, 4]).astype(int)


def compute_rfm_segments(sales_df: pd.DataFrame) -> pd.DataFrame:
    """Compute per-customer RFM metrics, 1–4 scores, and segment labels."""
    eligible = sales_df[(sales_df["is_registered"] == 1) & (sales_df["is_return"] == 0)].copy()
    if eligible.empty:
        return pd.DataFrame(
            columns=[
                "customer_id",
                "recency_days",
                "frequency",
                "monetary",
                "r_score",
                "f_score",
                "m_score",
                "rfm_segment",
            ]
        )

    eligible["dt"] = pd.to_datetime(eligible["full_date"])
    ref_date = eligible["dt"].max() + pd.Timedelta(days=1)

    rfm = (
        eligible.groupby("customer_id", as_index=False)
        .agg(
            last_purchase=("dt", "max"),
            frequency=("invoice_no", "nunique"),
            monetary=("line_total", "sum"),
        )
    )
    rfm = rfm[rfm["monetary"] > 0].copy().reset_index(drop=True)
    if len(rfm) < 4:
        rfm["recency_days"] = (ref_date - rfm["last_purchase"]).dt.days.astype(int)
        rfm["r_score"] = 2
        rfm["f_score"] = 2
        rfm["m_score"] = 2
        rfm["rfm_segment"] = "Standard"
        return rfm.drop(columns=["last_purchase"])

    rfm["recency_days"] = (ref_date - rfm["last_purchase"]).dt.days.astype(int)
    rfm["r_score"] = _assign_quartile_scores(rfm["recency_days"], ascending=False)
    rfm["f_score"] = _assign_quartile_scores(rfm["frequency"], ascending=True)
    rfm["m_score"] = _assign_quartile_scores(rfm["monetary"], ascending=True)

    def _label(row: pd.Series) -> str:
        r, f, m = int(row["r_score"]), int(row["f_score"]), int(row["m_score"])
        if r >= 3 and f >= 3 and m >= 3:
            return "Champions"
        if f >= 3 and m >= 2:
            return "Loyal Customers"
        if r >= 3 and f <= 2:
            return "Recent / Promising"
        if r <= 2 and m >= 3:
            return "At-Risk High Spenders"
        return "Needs Attention / Dormant"

    rfm["rfm_segment"] = rfm.apply(_label, axis=1)
    rfm["monetary"] = rfm["monetary"].round(2)
    return rfm.drop(columns=["last_purchase"])


def summarize_rfm_segments(rfm_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate customer count, average recency/frequency, and revenue per RFM segment."""
    if rfm_df.empty:
        return pd.DataFrame(
            columns=["rfm_segment", "customer_count", "avg_recency_days", "avg_frequency", "total_revenue"]
        )
    return (
        rfm_df.groupby("rfm_segment", as_index=False)
        .agg(
            customer_count=("customer_id", "count"),
            avg_recency_days=("recency_days", "mean"),
            avg_frequency=("frequency", "mean"),
            total_revenue=("monetary", "sum"),
        )
        .sort_values("total_revenue", ascending=False)
        .round({"avg_recency_days": 1, "avg_frequency": 2, "total_revenue": 2})
        .reset_index(drop=True)
    )
