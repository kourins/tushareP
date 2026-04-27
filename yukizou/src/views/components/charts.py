"""
Chart Components
Interactive visualizations using Plotly
"""

import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
import streamlit as st
from typing import Optional, List, Dict, Any


# Theme colors
COLORS = {
    "primary": "#00c9a7",
    "primary_dark": "#00a88a",
    "background": "#0b0f19",
    "surface": "#161b28",
    "border": "#2d3748",
    "text_primary": "#fafafa",
    "text_secondary": "#94a3b8",
    "bullish": "#00c853",
    "bearish": "#ff5252",
    "warning": "#ffb74d",
    "info": "#4fc3f7",
}


def get_plotly_template():
    """Get custom Plotly template for dark theme"""
    return go.layout.Template(
        layout=go.Layout(
            paper_bgcolor=COLORS["background"],
            plot_bgcolor=COLORS["surface"],
            font=dict(color=COLORS["text_primary"], family="Arial, sans-serif"),
            title_font=dict(color=COLORS["text_primary"], size=16),
            xaxis=dict(
                gridcolor=COLORS["border"],
                linecolor=COLORS["border"],
                tickcolor=COLORS["text_secondary"],
            ),
            yaxis=dict(
                gridcolor=COLORS["border"],
                linecolor=COLORS["border"],
                tickcolor=COLORS["text_secondary"],
            ),
            hoverlabel=dict(
                bgcolor=COLORS["surface_elevated"],
                bordercolor=COLORS["border"],
                font_color=COLORS["text_primary"],
            ),
            legend=dict(
                bgcolor="rgba(0,0,0,0)",
                font_color=COLORS["text_primary"],
            ),
        )
    )


def render_anomaly_scatter(
    df: pd.DataFrame,
    x_col: str = "volatility",
    y_col: str = "anomaly_score",
    color_col: Optional[str] = "signal",
    title: str = "AI Anomaly Detection Map",
    height: int = 500,
) -> go.Figure:
    """
    Render interactive scatter plot for anomaly detection.

    Args:
        df: DataFrame with anomaly data
        x_col: Column for x-axis
        y_col: Column for y-axis
        color_col: Column for color coding
        title: Chart title
        height: Chart height in pixels

    Returns:
        Plotly Figure object
    """
    # Color mapping for signals
    color_map = {
        "🟢 逆張り買い": COLORS["bullish"],
        "🔴 順張り売り": COLORS["bearish"],
        "⚪️ NORMAL": COLORS["text_secondary"],
    }

    fig = px.scatter(
        df,
        x=x_col,
        y=y_col,
        color=color_col if color_col else None,
        color_discrete_map=color_map if color_col else None,
        hover_data=["ts_code", "price_change_pct", "volume_zscore"],
        title=title,
        height=height,
        template=get_plotly_template(),
    )

    fig.update_layout(
        showlegend=True,
        legend_title_text="Signal Type",
        xaxis_title=x_col.replace("_", " ").title(),
        yaxis_title=y_col.replace("_", " ").title(),
        margin=dict(l=60, r=40, t=60, b=60),
    )

    fig.update_traces(
        marker=dict(size=10, line=dict(width=1, color="rgba(255,255,255,0.2)")),
        selector=dict(mode="markers"),
    )

    return fig


def render_score_distribution(
    df: pd.DataFrame,
    score_col: str = "anomaly_score",
    title: str = "Anomaly Score Distribution",
    height: int = 400,
    bins: int = 30,
) -> go.Figure:
    """
    Render histogram showing distribution of anomaly scores.

    Args:
        df: DataFrame with anomaly scores
        score_col: Column containing scores
        title: Chart title
        height: Chart height
        bins: Number of histogram bins

    Returns:
        Plotly Figure object
    """
    fig = px.histogram(
        df,
        x=score_col,
        nbins=bins,
        title=title,
        height=height,
        template=get_plotly_template(),
    )

    fig.update_layout(
        xaxis_title="Anomaly Score",
        yaxis_title="Count",
        margin=dict(l=60, r=40, t=60, b=60),
        showlegend=False,
    )

    fig.update_traces(
        marker_color=COLORS["primary"],
        marker_line_color=COLORS["primary_dark"],
        marker_line_width=1,
        opacity=0.8,
    )

    # Add vertical lines for thresholds
    fig.add_vline(
        x=50,
        line_dash="dash",
        line_color=COLORS["warning"],
        annotation_text="Medium Risk",
        annotation_position="top",
    )

    fig.add_vline(
        x=75,
        line_dash="dash",
        line_color=COLORS["bearish"],
        annotation_text="High Risk",
        annotation_position="top",
    )

    return fig


def render_signal_heatmap(
    df: pd.DataFrame,
    industry_col: str = "industry",
    signal_col: str = "signal",
    value_col: str = "anomaly_score",
    title: str = "Signal Heatmap by Industry",
    height: int = 600,
) -> go.Figure:
    """
    Render heatmap showing signals by industry sector.

    Args:
        df: DataFrame with industry and signal data
        industry_col: Column for industry names
        signal_col: Column for signal types
        value_col: Column for values to aggregate
        title: Chart title
        height: Chart height

    Returns:
        Plotly Figure object
    """
    # Pivot data for heatmap
    pivot_df = df.pivot_table(
        index=industry_col,
        columns=signal_col,
        values=value_col,
        aggfunc="count",
        fill_value=0,
    )

    fig = px.imshow(
        pivot_df,
        text_auto=True,
        title=title,
        height=height,
        template=get_plotly_template(),
        color_continuous_scheme="RdYlGn",
    )

    fig.update_layout(
        xaxis_title="Signal Type",
        yaxis_title="Industry",
        margin=dict(l=150, r=40, t=60, b=60),
    )

    fig.update_xaxes(tickangle=-45)

    return fig


def render_equity_curve(
    df: pd.DataFrame,
    date_col: str = "trade_date",
    equity_col: str = "equity",
    benchmark_col: Optional[str] = None,
    title: str = "Backtest Equity Curve",
    height: int = 400,
) -> go.Figure:
    """
    Render equity curve for backtest results.

    Args:
        df: DataFrame with backtest results
        date_col: Column for dates
        equity_col: Column for equity values
        benchmark_col: Optional column for benchmark comparison
        title: Chart title
        height: Chart height

    Returns:
        Plotly Figure object
    """
    fig = go.Figure()

    # Strategy equity
    fig.add_trace(
        go.Scatter(
            x=df[date_col],
            y=df[equity_col],
            mode="lines",
            name="Strategy",
            line=dict(color=COLORS["primary"], width=2),
        )
    )

    # Optional benchmark
    if benchmark_col and benchmark_col in df.columns:
        fig.add_trace(
            go.Scatter(
                x=df[date_col],
                y=df[benchmark_col],
                mode="lines",
                name="Benchmark",
                line=dict(color=COLORS["text_secondary"], width=2, dash="dash"),
            )
        )

    fig.update_layout(
        title=title,
        xaxis_title="Date",
        yaxis_title="Equity",
        height=height,
        template=get_plotly_template(),
        showlegend=True,
        margin=dict(l=60, r=40, t=60, b=60),
    )

    return fig


def render_drawdown_chart(
    df: pd.DataFrame,
    date_col: str = "trade_date",
    drawdown_col: str = "drawdown",
    title: str = "Drawdown Analysis",
    height: int = 300,
) -> go.Figure:
    """
    Render drawdown chart for backtest analysis.

    Args:
        df: DataFrame with drawdown data
        date_col: Column for dates
        drawdown_col: Column for drawdown values
        title: Chart title
        height: Chart height

    Returns:
        Plotly Figure object
    """
    fig = go.Figure()

    fig.add_trace(
        go.Scatter(
            x=df[date_col],
            y=df[drawdown_col],
            mode="lines",
            fill="tozeroy",
            name="Drawdown",
            line=dict(color=COLORS["bearish"], width=1),
            fillcolor="rgba(255, 82, 82, 0.3)",
        )
    )

    fig.update_layout(
        title=title,
        xaxis_title="Date",
        yaxis_title="Drawdown %",
        height=height,
        template=get_plotly_template(),
        showlegend=False,
        margin=dict(l=60, r=40, t=60, b=60),
    )

    fig.update_yaxes(tickformat=".0f%")

    return fig


def render_volatility_chart(
    df: pd.DataFrame,
    date_col: str = "trade_date",
    vol_col: str = "volatility",
    ma_col: Optional[str] = None,
    title: str = "Volatility Over Time",
    height: int = 350,
) -> go.Figure:
    """
    Render volatility chart with optional moving average.

    Args:
        df: DataFrame with volatility data
        date_col: Column for dates
        vol_col: Column for volatility values
        ma_col: Optional column for moving average
        title: Chart title
        height: Chart height

    Returns:
        Plotly Figure object
    """
    fig = go.Figure()

    fig.add_trace(
        go.Scatter(
            x=df[date_col],
            y=df[vol_col],
            mode="lines",
            name="Volatility",
            line=dict(color=COLORS["info"], width=1.5),
        )
    )

    if ma_col and ma_col in df.columns:
        fig.add_trace(
            go.Scatter(
                x=df[date_col],
                y=df[ma_col],
                mode="lines",
                name="MA",
                line=dict(color=COLORS["primary"], width=2, dash="dash"),
            )
        )

    fig.update_layout(
        title=title,
        xaxis_title="Date",
        yaxis_title="Volatility",
        height=height,
        template=get_plotly_template(),
        showlegend=True,
        margin=dict(l=60, r=40, t=60, b=60),
    )

    return fig


def render_radar_chart(
    categories: List[str],
    values: List[float],
    title: str = "Stock Analysis Radar",
    max_value: float = 100,
) -> go.Figure:
    """
    Render radar chart for multi-dimensional stock analysis.

    Args:
        categories: List of category names
        values: List of values for each category
        title: Chart title
        max_value: Maximum value for the radar

    Returns:
        Plotly Figure object
    """
    # Close the radar chart by repeating first value
    categories_closed = categories + [categories[0]]
    values_closed = values + [values[0]]

    fig = go.Figure()

    fig.add_trace(
        go.Scatterpolar(
            r=values_closed,
            theta=categories_closed,
            fill="toself",
            name="Stock",
            line_color=COLORS["primary"],
            fillcolor="rgba(0, 201, 167, 0.3)",
        )
    )

    fig.update_layout(
        polar=dict(
            radialaxis=dict(
                visible=True,
                range=[0, max_value],
                gridcolor=COLORS["border"],
                linecolor=COLORS["border"],
                tickcolor=COLORS["text_secondary"],
            ),
            angularaxis=dict(
                gridcolor=COLORS["border"],
                linecolor=COLORS["border"],
                tickcolor=COLORS["text_primary"],
            ),
            bgcolor=COLORS["surface"],
        ),
        showlegend=False,
        title=title,
        height=400,
        template=get_plotly_template(),
    )

    return fig
