"""UI smoke and interaction tests for the SalesIQ Streamlit dashboard."""

from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

APP_PATH = Path(__file__).resolve().parent.parent / "app.py"


def test_salesiq_streamlit_dashboard_and_interactions(
    temp_star_db: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    st.cache_data.clear()
    monkeypatch.setenv("SALESIQ_DB_PATH", str(temp_star_db))

    at = AppTest.from_file(str(APP_PATH), default_timeout=20)
    at.run()
    assert not at.exception
    assert not at.error
    metric_map = {m.label: m.value for m in at.metric}
    assert "Net Revenue" in metric_map
    assert "Completed Orders" in metric_map
    assert "Average Order Value" in metric_map
    assert metric_map["Completed Orders"] == "7"

    # Filter by country ("France") via sidebar multiselect
    country_ms = [m for m in at.sidebar.multiselect if "Countries" in m.label]
    assert country_ms
    country_ms[0].select("France").run()
    assert not at.exception
    filtered_metrics = {m.label: m.value for m in at.metric}
    assert filtered_metrics["Completed Orders"] == "2"

    # Execute read-only SQL Query Explorer button
    sql_buttons = [btn for btn in at.button if btn.label == "Execute SQL Query"]
    assert sql_buttons
    sql_buttons[0].click().run()
    assert not at.exception
    assert any("Returned" in s.value for s in at.success)
