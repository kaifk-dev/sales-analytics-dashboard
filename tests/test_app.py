"""UI smoke and interaction tests for the SalesIQ Streamlit dashboard."""

from pathlib import Path
from unittest.mock import patch

import streamlit as st
from streamlit.testing.v1 import AppTest

APP_PATH = Path(__file__).resolve().parent.parent / "app.py"


def test_salesiq_streamlit_dashboard_and_interactions(temp_star_db: Path) -> None:
    st.cache_data.clear()
    with (
        patch("app.DB_PATH", temp_star_db),
        patch("src.analytics.DB_PATH", temp_star_db),
    ):
        at = AppTest.from_file(str(APP_PATH), default_timeout=20)
        at.run()
        assert not at.exception
        metric_labels = {m.label for m in at.metric}
        assert "Net Revenue" in metric_labels
        assert "Completed Orders" in metric_labels
        assert "Average Order Value" in metric_labels

        # Filter by country ("France") via sidebar multiselect
        country_ms = [m for m in at.sidebar.multiselect if "Countries" in m.label]
        assert country_ms
        country_ms[0].select("France").run()
        assert not at.exception

        # Execute read-only SQL Query Explorer button
        sql_buttons = [btn for btn in at.button if btn.label == "Execute SQL Query"]
        assert sql_buttons
        sql_buttons[0].click().run()
        assert not at.exception
        assert any("Returned" in s.value for s in at.success)
