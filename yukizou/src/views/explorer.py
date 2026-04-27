"""
Stock Explorer View
Individual stock analysis with charts and AI comments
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

from src.views.components.layouts import section_header, render_empty_state
from src.views.components.cards import render_metric_row, render_stat_card
from src.core.anomaly_engine import AnomalyEngine


def fetch_stock_data():
    """Fetch all stock data for explorer"""
    db_path = str(project_root.parent / "shared_data" / "raw.duckdb")
    
    try:
        engine = AnomalyEngine(db_path, strategy_name="anomaly_v1")
        df = engine.fetch_latest_anomalies()
        
        if df is None or df.empty:
            return None
        
        # Add industry info from DuckDB
        import duckdb
        con = duckdb.connect(db_path, read_only=True)
        
        ts_codes = df["ts_code"].unique().tolist()
        
        if ts_codes:
            ts_codes_str = ",".join([f"'{c}'" for c in ts_codes])
            info_df = con.execute(
                f"SELECT DISTINCT ts_code, name, industry FROM stock_basic WHERE ts_code IN ({ts_codes_str})"
            ).df()
            df = df.merge(info_df, on="ts_code", how="left")
        
        con.close()
        return df
        
    except Exception as e:
        st.error(f"データの取得に失敗しました：{str(e)}")
        return None


def render_explorer_view():
    """Render the stock explorer view"""
    
    # Search filters
    col1, col2, col3 = st.columns([2, 2, 1])
    
    with col1:
        search_query = st.text_input(
            "🔍 銘柄検索",
            placeholder="銘柄コードまたは名称で検索...",
            key="stock_search",
        )
    
    with col2:
        industry_filter = st.selectbox(
            "業種フィルタ",
            options=["全部"] + list(set(pd.Series([]))),  # Will be populated from data
            key="industry_filter",
        )
    
    with col3:
        signal_filter = st.selectbox(
            "シグナル",
            options=["全部", "🟢 買い", "🔴 売り", "⚪️ 観察"],
            key="signal_filter",
        )
    
    # Fetch data
    with st.spinner("銘柄データを取得中..."):
        df = fetch_stock_data()
    
    if df is None or df.empty:
        render_empty_state(
            title="銘柄データが利用できません",
            message="market-base でデータを収集し、distribution を実行してください。",
            icon="📭",
        )
        return
    
    # Populate industry filter options
    if "industry" in df.columns:
        industries = ["全部"] + sorted(df["industry"].dropna().unique().tolist())
        industry_options = st.session_state.get("industry_options", industries)
        st.session_state["industry_options"] = industries
    
    # Apply filters
    filtered_df = df.copy()
    
    if search_query:
        if "name" in filtered_df.columns:
            filtered_df = filtered_df[
                filtered_df["name"].str.contains(search_query, na=False, case=False)
                | filtered_df["ts_code"].str.contains(search_query, na=False)
            ]
        else:
            filtered_df = filtered_df[
                filtered_df["ts_code"].str.contains(search_query, na=False)
            ]
    
    if signal_filter != "全部":
        if signal_filter == "🟢 買い":
            filtered_df = filtered_df[filtered_df["signal"].str.contains("🟢", na=False)]
        elif signal_filter == "🔴 売り":
            filtered_df = filtered_df[filtered_df["signal"].str.contains("🔴", na=False)]
        else:
            filtered_df = filtered_df[filtered_df["signal"] == "⚪️ NORMAL"]
    
    st.info(f"📊 **{len(filtered_df):,} 銘柄** が条件に一致しました")
    
    st.divider()
    
    # Stock list
    section_header(
        title="銘柄リスト",
        subtitle="詳細を表示する銘柄を選択してください",
        icon="📋",
        show_divider=True,
    )
    
    if filtered_df.empty:
        st.warning("条件に一致する銘柄がありません。")
        return
    
    # Format for display
    display_df = filtered_df.copy()
    
    if "name" in display_df.columns:
        display_df["表示名"] = display_df["ts_code"] + " - " + display_df["name"].fillna("")
    else:
        display_df["表示名"] = display_df["ts_code"]
    
    display_df["AI スコア"] = display_df["anomaly_score"].round(1)
    display_df["シグナル"] = display_df["signal"]
    display_df["前日比"] = (display_df["price_change_pct"] * 100).round(2).astype(str) + "%"
    
    # Selection
    selected_option = st.selectbox(
        "銘柄を選択",
        options=display_df["表示名"].tolist(),
        index=0,
        key="stock_selector",
    )
    
    if selected_option:
        selected_row = display_df[display_df["表示名"] == selected_option].iloc[0]
        st.session_state["selected_code"] = selected_row["ts_code"]
        
        # Display selected stock info
        st.divider()
        
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric(
                label="銘柄コード",
                value=selected_row["ts_code"],
            )
        
        with col2:
            if "name" in selected_row:
                st.metric(
                    label="銘柄名",
                    value=selected_row["name"],
                )
        
        with col3:
            st.metric(
                label="AI スコア",
                value=f"{selected_row['anomaly_score']:.1f}",
            )
        
        with col4:
            st.metric(
                label="シグナル",
                value=selected_row["signal"],
            )
        
        # Detailed metrics
        st.divider()
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("#### 📊 価格指標")
            render_metric_row("前日比", f"{(selected_row['price_change_pct'] * 100):.2f}%")
            render_metric_row("ボラティリティ", f"{selected_row['volatility']:.4f}")
            render_metric_row("出来高 Z スコア", f"{selected_row['volume_zscore']:.2f}")
        
        with col2:
            st.markdown("#### 📈 技術指標")
            if "total_mv" in selected_row:
                render_metric_row("時価総額", f"{selected_row['total_mv']:,.0f} 万元")
            if "turnover_rate" in selected_row:
                render_metric_row("出来高率", f"{(selected_row['turnover_rate'] * 100):.2f}%")
        
        # Action buttons
        st.divider()
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            if st.button("📈 チャートを表示", use_container_width=True, type="primary"):
                st.info("チャート機能は開発中です。")
        
        with col2:
            if st.button("🤖 AI 分析を表示", use_container_width=True):
                st.info("AI 分析機能は開発中です。")
        
        with col3:
            if st.button("🔖 お気に入りに追加", use_container_width=True):
                st.success("お気に入りに追加されました！")
