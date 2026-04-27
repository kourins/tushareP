"""
Dashboard View
Main overview page with KPIs and market summary
"""

import streamlit as st
import pandas as pd
from pathlib import Path
import sys
from datetime import datetime, timedelta

# Add project root to path
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.append(str(project_root))

from src.views.components.styles import inject_css
from src.views.components.cards import render_kpi_card, render_signal_card
from src.views.components.charts import (
    render_anomaly_scatter,
    render_score_distribution,
)
from src.views.components.layouts import section_header, render_empty_state
from src.core.anomaly_engine import AnomalyEngine


def get_market_overview_data():
    """Fetch market overview data from database"""
    db_path = str(project_root.parent / "shared_data" / "raw.duckdb")
    
    try:
        engine = AnomalyEngine(db_path, strategy_name="anomaly_v1")
        df = engine.fetch_latest_anomalies()
        
        if df is None or df.empty:
            return None, None, None
        
        latest_date = df["trade_date"].iloc[0]
        
        # Calculate signal counts
        buy_signals = len(df[df["signal"].str.contains("🟢", na=False)])
        sell_signals = len(df[df["signal"].str.contains("🔴", na=False)])
        normal_count = len(df[df["signal"] == "⚪️ NORMAL"])
        total_stocks = len(df)
        
        # Calculate average anomaly score
        avg_score = df["anomaly_score"].mean()
        
        # High risk stocks (score > 75)
        high_risk_count = len(df[df["anomaly_score"] > 75])
        
        stats = {
            "latest_date": latest_date,
            "total_stocks": total_stocks,
            "buy_signals": buy_signals,
            "sell_signals": sell_signals,
            "normal_count": normal_count,
            "avg_score": avg_score,
            "high_risk_count": high_risk_count,
        }
        
        return df, latest_date, stats
        
    except Exception as e:
        st.error(f"データの取得に失敗しました：{str(e)}")
        return None, None, None


def render_dashboard_view():
    """Render the main dashboard view"""
    
    # Fetch data
    with st.spinner("市場データを取得中..."):
        df, latest_date, stats = get_market_overview_data()
    
    if df is None or stats is None:
        render_empty_state(
            title="データが利用できません",
            message="market-base でデータを収集し、distribution を実行してください。",
            icon="📭",
        )
        return
    
    # Display date info
    st.info(f"📅 **基準日**: {latest_date} (全 {stats['total_stocks']:,} 銘柄を分析)")
    
    # KPI Row 1: Signal Summary
    section_header(
        title="シグナルサマリー",
        subtitle="AI による異常検知結果の概要",
        icon="📊",
        show_divider=True,
    )
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        render_signal_card(
            signal_type="buy",
            count=stats["buy_signals"],
            percentage=(stats["buy_signals"] / stats["total_stocks"] * 100) if stats["total_stocks"] > 0 else 0,
        )
    
    with col2:
        render_signal_card(
            signal_type="sell",
            count=stats["sell_signals"],
            percentage=(stats["sell_signals"] / stats["total_stocks"] * 100) if stats["total_stocks"] > 0 else 0,
        )
    
    with col3:
        render_signal_card(
            signal_type="neutral",
            count=stats["normal_count"],
            percentage=(stats["normal_count"] / stats["total_stocks"] * 100) if stats["total_stocks"] > 0 else 0,
        )
    
    with col4:
        render_kpi_card(
            title="ハイリスク",
            value=f"{stats['high_risk_count']:,}",
            delta=f"{stats['high_risk_count'] / stats['total_stocks'] * 100:.1f}%" if stats["total_stocks"] > 0 else None,
            icon="⚠️",
            help_text="AI スコア 75 以上の銘柄数",
        )
    
    st.divider()
    
    # KPI Row 2: Market Statistics
    section_header(
        title="市場統計",
        subtitle="市場全体の統計情報",
        icon="📈",
        show_divider=True,
    )
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        render_kpi_card(
            title="平均 AI スコア",
            value=f"{stats['avg_score']:.1f}",
            icon="🎯",
            help_text="全銘柄の AI 異常スコアの平均値",
        )
    
    with col2:
        render_kpi_card(
            title="アクティブ率",
            value=f"{(stats['buy_signals'] + stats['sell_signals']) / stats['total_stocks'] * 100:.1f}%" if stats["total_stocks"] > 0 else "0%",
            icon="⚡",
            help_text="何らかのシグナルが出ている銘柄の割合",
        )
    
    with col3:
        render_kpi_card(
            title="分析対象銘柄数",
            value=f"{stats['total_stocks']:,}",
            icon="🏢",
            help_text="分析の対象となっている銘柄の総数",
        )
    
    st.divider()
    
    # Charts Section
    col1, col2 = st.columns(2)
    
    with col1:
        section_header(
            title="AI 異常検知マップ",
            subtitle="ボラティリティ vsAI スコア",
            icon="🗺️",
            show_divider=False,
        )
        
        if len(df) > 0:
            fig = render_anomaly_scatter(
                df,
                x_col="volatility",
                y_col="anomaly_score",
                color_col="signal",
                height=400,
            )
            st.plotly_chart(fig, use_container_width=True)
    
    with col2:
        section_header(
            title="AI スコア分布",
            subtitle="銘柄別の AI スコアの分布",
            icon="📊",
            show_divider=False,
        )
        
        if len(df) > 0:
            fig = render_score_distribution(
                df,
                score_col="anomaly_score",
                height=400,
            )
            st.plotly_chart(fig, use_container_width=True)
    
    st.divider()
    
    # Recent Signals Table
    section_header(
        title="最新シグナル",
        subtitle="AI スコアの高い順に表示",
        icon="🔔",
        show_divider=True,
    )
    
    # Show top signals
    signals_df = df[df["signal"] != "⚪️ NORMAL"].copy()
    
    if not signals_df.empty:
        signals_df = signals_df.sort_values("anomaly_score", ascending=False).head(20)
        
        # Format for display
        display_df = signals_df[
            ["ts_code", "anomaly_score", "signal", "price_change_pct", "volume_zscore"]
        ].copy()
        
        display_df["anomaly_score"] = display_df["anomaly_score"].round(1)
        display_df["price_change_pct"] = (display_df["price_change_pct"] * 100).round(2).astype(str) + "%"
        display_df["volume_zscore"] = display_df["volume_zscore"].round(2)
        
        display_df = display_df.rename(
            columns={
                "ts_code": "Ticker",
                "anomaly_score": "AI スコア",
                "signal": "シグナル",
                "price_change_pct": "前日比",
                "volume_zscore": "出来高 Z スコア",
            }
        )
        
        st.dataframe(
            display_df,
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("現在、アクティブなシグナルはありません。")
    
    # Quick actions
    st.divider()
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if st.button("🤖 AI 異常検知ページへ", use_container_width=True, type="primary"):
            st.session_state["current_page"] = "anomaly"
            st.rerun()
    
    with col2:
        if st.button("📈 銘柄 Explorer", use_container_width=True):
            st.session_state["current_page"] = "explorer"
            st.rerun()
    
    with col3:
        if st.button("🧪 シミュレーション", use_container_width=True):
            st.session_state["current_page"] = "simulation"
            st.rerun()
