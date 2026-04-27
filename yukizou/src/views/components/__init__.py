"""
yukizou Component Library
Reusable UI components for the Streamlit dashboard
"""

from .styles import inject_css, get_theme_colors
from .cards import render_kpi_card, render_signal_card, render_metric_row
from .charts import (
    render_anomaly_scatter,
    render_score_distribution,
    render_signal_heatmap,
    render_equity_curve,
    render_drawdown_chart,
)
from .tables import render_enhanced_table, render_signal_table
from .layouts import page_container, section_header, card_grid

__all__ = [
    # Styles
    "inject_css",
    "get_theme_colors",
    # Cards
    "render_kpi_card",
    "render_signal_card",
    "render_metric_row",
    # Charts
    "render_anomaly_scatter",
    "render_score_distribution",
    "render_signal_heatmap",
    "render_equity_curve",
    "render_drawdown_chart",
    # Tables
    "render_enhanced_table",
    "render_signal_table",
    # Layouts
    "page_container",
    "section_header",
    "card_grid",
]
