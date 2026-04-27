"""
Table Components
Enhanced data tables with formatting and interactivity
"""

import streamlit as st
import pandas as pd
from typing import Optional, List, Dict, Any, Callable


def format_currency(value: float, prefix: str = "¥", decimals: int = 0) -> str:
    """Format value as currency"""
    if pd.isna(value):
        return "-"
    return f"{prefix}{value:,.{decimals}f}"


def format_percentage(value: float, decimals: int = 2) -> str:
    """Format value as percentage"""
    if pd.isna(value):
        return "-"
    return f"{value:.{decimals}f}%"


def format_number(value: float, decimals: int = 2) -> str:
    """Format value as number with thousands separator"""
    if pd.isna(value):
        return "-"
    return f"{value:,.{decimals}f}"


def color_negative_red(val):
    """Color negative values red, positive green"""
    if pd.isna(val):
        return ""
    try:
        if isinstance(val, str):
            # Handle percentage strings
            if "%" in val:
                val = float(val.replace("%", ""))
            else:
                val = float(val)
        color = "#ff5252" if val < 0 else "#00c853" if val > 0 else "#fafafa"
        return f"color: {color}"
    except:
        return ""


def render_enhanced_table(
    df: pd.DataFrame,
    column_formats: Optional[Dict[str, Dict[str, Any]]] = None,
    highlight_cols: Optional[List[str]] = None,
    use_container_width: bool = True,
    hide_index: bool = True,
) -> None:
    """
    Render an enhanced dataframe with custom formatting.

    Args:
        df: DataFrame to display
        column_formats: Dict of column configs {col: {"type": "currency"|"percent"|"number", "decimals": int}}
        highlight_cols: List of columns to apply conditional formatting
        use_container_width: Whether to use full container width
        hide_index: Whether to hide the index column
    """
    # Create a copy to avoid modifying original
    display_df = df.copy()

    # Apply formatting
    if column_formats:
        for col, fmt_config in column_formats.items():
            if col in display_df.columns:
                fmt_type = fmt_config.get("type", "number")
                decimals = fmt_config.get("decimals", 2)

                if fmt_type == "currency":
                    prefix = fmt_config.get("prefix", "¥")
                    display_df[col] = display_df[col].apply(
                        lambda x: format_currency(x, prefix, decimals)
                    )
                elif fmt_type == "percent":
                    display_df[col] = display_df[col].apply(
                        lambda x: format_percentage(x, decimals)
                    )
                elif fmt_type == "number":
                    display_df[col] = display_df[col].apply(
                        lambda x: format_number(x, decimals)
                    )

    # Apply conditional formatting if highlight columns specified
    if highlight_cols:
        styled_df = display_df.style.applymap(
            color_negative_red, subset=highlight_cols
        )
        st.dataframe(
            styled_df,
            use_container_width=use_container_width,
            hide_index=hide_index,
        )
    else:
        st.dataframe(
            display_df,
            use_container_width=use_container_width,
            hide_index=hide_index,
        )


def render_signal_table(
    df: pd.DataFrame,
    signal_col: str = "signal",
    score_col: str = "anomaly_score",
    use_container_width: bool = True,
) -> None:
    """
    Render a table specifically for anomaly signals with color coding.

    Args:
        df: DataFrame with signal data
        signal_col: Column containing signal types
        score_col: Column containing anomaly scores
        use_container_width: Whether to use full container width
    """
    # Create display dataframe
    display_df = df.copy()

    # Format key columns
    if score_col in display_df.columns:
        display_df[score_col] = display_df[score_col].round(1)

    if "price_change_pct" in display_df.columns:
        display_df["price_change_pct"] = (
            display_df["price_change_pct"] * 100
        ).round(2).astype(str) + "%"

    if "volatility" in display_df.columns:
        display_df["volatility"] = display_df["volatility"].round(4)

    if "volume_zscore" in display_df.columns:
        display_df["volume_zscore"] = display_df["volume_zscore"].round(2)

    # Define column order for display
    display_columns = [
        "ts_code",
        "anomaly_score",
        "signal",
        "price_change_pct",
        "volume_zscore",
        "volatility",
    ]

    # Filter to only existing columns
    existing_cols = [col for col in display_columns if col in display_df.columns]
    display_df = display_df[existing_cols]

    # Rename columns for display
    column_names = {
        "ts_code": "Ticker",
        "anomaly_score": "AI スコア",
        "signal": "シグナル",
        "price_change_pct": "前日比",
        "volume_zscore": "出来高 Z スコア",
        "volatility": "ボラティリティ",
    }

    display_df = display_df.rename(columns=column_names)

    # Apply signal-based row coloring
    def color_signal(row):
        signal = row.get("シグナル", "")
        if "🟢" in signal:
            return ["background-color: rgba(0, 200, 83, 0.1)"] * len(row)
        elif "🔴" in signal:
            return ["background-color: rgba(255, 82, 82, 0.1)"] * len(row)
        else:
            return [""] * len(row)

    styled_df = display_df.style.apply(color_signal, axis=1)

    st.dataframe(
        styled_df,
        use_container_width=use_container_width,
        hide_index=True,
    )


def render_comparison_table(
    df: pd.DataFrame,
    compare_col: str,
    value_cols: List[str],
    use_container_width: bool = True,
) -> None:
    """
    Render a comparison table for comparing multiple items.

    Args:
        df: DataFrame with comparison data
        compare_col: Column to use as row index (e.g., metric names)
        value_cols: Columns to compare (e.g., different strategies)
        use_container_width: Whether to use full container width
    """
    # Pivot the data for comparison display
    pivot_df = df.pivot(
        index=compare_col,
        values=value_cols,
    )

    # Format numeric values
    formatted_df = pivot_df.copy()
    for col in formatted_df.columns:
        formatted_df[col] = formatted_df[col].apply(
            lambda x: f"{x:,.2f}" if pd.notna(x) else "-"
        )

    st.dataframe(
        formatted_df,
        use_container_width=use_container_width,
        hide_index=False,
    )


def render_summary_stats(
    df: pd.DataFrame,
    columns: Optional[List[str]] = None,
) -> None:
    """
    Render summary statistics for a DataFrame.

    Args:
        df: DataFrame to summarize
        columns: Specific columns to summarize (None for all numeric)
    """
    if columns:
        df_numeric = df[columns]
    else:
        df_numeric = df.select_dtypes(include=["number"])

    # Calculate statistics
    stats = {
        "Count": df_numeric.count(),
        "Mean": df_numeric.mean(),
        "Std": df_numeric.std(),
        "Min": df_numeric.min(),
        "25%": df_numeric.quantile(0.25),
        "50%": df_numeric.quantile(0.50),
        "75%": df_numeric.quantile(0.75),
        "Max": df_numeric.max(),
    }

    stats_df = pd.DataFrame(stats)

    # Format for display
    formatted_stats = stats_df.copy()
    for col in formatted_stats.columns:
        formatted_stats[col] = formatted_stats[col].apply(
            lambda x: f"{x:,.2f}" if pd.notna(x) else "-"
        )

    st.dataframe(
        formatted_stats,
        use_container_width=True,
        hide_index=False,
    )
