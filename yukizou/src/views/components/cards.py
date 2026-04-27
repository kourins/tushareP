"""
Card Components
KPI cards, metric displays, and info cards
"""

import streamlit as st
from typing import Optional, Tuple


def render_kpi_card(
    title: str,
    value: str,
    delta: Optional[str] = None,
    delta_color: str = "normal",
    icon: str = "📊",
    help_text: Optional[str] = None,
) -> None:
    """
    Render a KPI metric card with optional delta indicator.

    Args:
        title: Card title/label
        value: Main value to display
        delta: Optional delta value (e.g., "+5.2%")
        delta_color: "normal", "positive", "negative", "inverse"
        icon: Emoji icon for the card
        help_text: Optional tooltip text
    """
    with st.container():
        if help_text:
            st.metric(
                label=f"{icon} {title}",
                value=value,
                delta=delta,
                delta_color=delta_color,
                help=help_text,
            )
        else:
            st.metric(
                label=f"{icon} {title}",
                value=value,
                delta=delta,
                delta_color=delta_color,
            )


def render_signal_card(
    signal_type: str,
    count: int,
    percentage: float,
    trend: Optional[float] = None,
) -> None:
    """
    Render a signal summary card for anomaly detection.

    Args:
        signal_type: Type of signal ("buy", "sell", "neutral")
        count: Number of signals detected
        percentage: Percentage of total stocks
        trend: Optional trend indicator (change from previous)
    """
    signal_config = {
        "buy": {
            "icon": "🟢",
            "label": "買いシグナル",
            "color": "positive",
            "bg_class": "signal-buy",
        },
        "sell": {
            "icon": "🔴",
            "label": "売りシグナル",
            "color": "negative",
            "bg_class": "signal-sell",
        },
        "neutral": {
            "icon": "⚪️",
            "label": "観察",
            "color": "normal",
            "bg_class": "signal-neutral",
        },
    }

    config = signal_config.get(signal_type, signal_config["neutral"])

    delta_text = None
    if trend is not None:
        delta_text = f"{trend:+.1f}%"

    st.metric(
        label=f"{config['icon']} {config['label']}",
        value=f"{count:,}",
        delta=delta_text,
        delta_color=config["color"],
        help=f"全銘柄の {percentage:.1f}%",
    )


def render_metric_row(
    label: str,
    value: str,
    prefix: str = "",
    suffix: str = "",
    help_text: Optional[str] = None,
) -> None:
    """
    Render a simple metric row for displaying key-value pairs.

    Args:
        label: Metric label
        value: Metric value
        prefix: Optional prefix (e.g., "¥", "$")
        suffix: Optional suffix (e.g., "%", "M")
        help_text: Optional tooltip
    """
    display_value = f"{prefix}{value}{suffix}"

    if help_text:
        st.markdown(
            f"""
        <div style="display: flex; justify-content: space-between; padding: 0.5rem 0; border-bottom: 1px solid #2d3748;">
            <span style="color: #94a3b8; font-size: 0.85rem;">{label}</span>
            <span style="color: #fafafa; font-weight: 600;">{display_value}</span>
        </div>
        """,
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            f"""
        <div style="display: flex; justify-content: space-between; padding: 0.5rem 0; border-bottom: 1px solid #2d3748;">
            <span style="color: #94a3b8; font-size: 0.85rem;">{label}</span>
            <span style="color: #fafafa; font-weight: 600;">{display_value}</span>
        </div>
        """,
            unsafe_allow_html=True,
        )


def render_info_card(
    title: str,
    content: str,
    icon: str = "ℹ️",
    level: str = "info",
) -> None:
    """
    Render an informational card with styled background.

    Args:
        title: Card title
        content: Main content text
        icon: Emoji icon
        level: "info", "warning", "error", "success"
    """
    level_config = {
        "info": {"color": "#4fc3f7", "bg": "rgba(79, 195, 247, 0.1)"},
        "warning": {"color": "#ffb74d", "bg": "rgba(255, 183, 77, 0.1)"},
        "error": {"color": "#ff5252", "bg": "rgba(255, 82, 82, 0.1)"},
        "success": {"color": "#00c853", "bg": "rgba(0, 200, 83, 0.1)"},
    }

    config = level_config.get(level, level_config["info"])

    st.markdown(
        f"""
    <div style="
        background-color: {config['bg']};
        border-left: 4px solid {config['color']};
        border-radius: 6px;
        padding: 1rem 1.25rem;
        margin: 1rem 0;
    ">
        <h4 style="color: {config['color']}; margin: 0 0 0.5rem 0;">{icon} {title}</h4>
        <p style="color: #e2e8f0; margin: 0; line-height: 1.5;">{content}</p>
    </div>
    """,
        unsafe_allow_html=True,
    )


def render_stat_card(
    title: str,
    stats: list[Tuple[str, str]],
    icon: str = "📈",
) -> None:
    """
    Render a card with multiple statistics.

    Args:
        title: Card title
        stats: List of (label, value) tuples
        icon: Emoji icon
    """
    st.markdown(
        f"""
    <div class="yukizou-card">
        <div class="yukizou-card-header">
            <h4 class="yukizou-card-title">{icon} {title}</h4>
        </div>
    </div>
    """,
        unsafe_allow_html=True,
    )

    for label, value in stats:
        render_metric_row(label, value)
