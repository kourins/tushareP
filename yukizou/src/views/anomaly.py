"""
AI Anomaly Detection View
Refactored with interactive charts and enhanced UI
"""

import streamlit as st
import pandas as pd
import json
from pathlib import Path
import sys

# Add project root to path
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.append(str(project_root))

from src.views.components.charts import (
    render_anomaly_scatter,
    render_score_distribution,
    render_signal_heatmap,
)
from src.views.components.tables import render_signal_table
from src.views.components.layouts import section_header, render_empty_state
from src.views.components.cards import render_info_card
from src.core.anomaly_engine import AnomalyEngine


def load_strategy(strategy_name: str = "anomaly_v1"):
    """Load strategy configuration"""
    strategy_path = project_root / "config" / "strategies" / f"{strategy_name}.json"
    
    if not strategy_path.exists():
        return None
    
    with open(strategy_path, "r", encoding="utf-8") as f:
        return json.load(f)


def fetch_anomaly_data(target_date: int = None):
    """Fetch anomaly detection data from database"""
    db_path = str(project_root.parent / "shared_data" / "raw.duckdb")
    
    try:
        engine = AnomalyEngine(db_path, strategy_name="anomaly_v1")
        df = engine.fetch_latest_anomalies(target_date=target_date)
        
        if df is None or df.empty:
            return None
        
        return df
        
    except Exception as e:
        st.error(f"データの取得に失敗しました：{str(e)}")
        return None


def render_anomaly_view():
    """Render the AI anomaly detection view"""
    
    # Load strategy config
    strategy = load_strategy("anomaly_v1")
    
    if strategy:
        # Strategy header
        st.markdown(
            f"""
        <div style="
            background-color: #1e293b;
            padding: 1.5rem;
            border-radius: 10px;
            border-left: 5px solid #00c9a7;
            margin-bottom: 1.5rem;
        ">
            <h3 style="color: #fafafa; margin: 0 0 0.5rem 0;">
                {strategy.get('name', 'AI Anomaly Detection')}
            </h3>
            <p style="color: #94a3b8; margin: 0; line-height: 1.5;">
                {strategy.get('description', 'AI-powered anomaly detection for Chinese stocks')}
            </p>
        </div>
        """,
            unsafe_allow_html=True,
        )
    
    # Date selector
    col1, col2 = st.columns([3, 1])
    
    with col1:
        st.markdown(
            """
        <div style="margin-bottom: 1rem;">
            <h3 style="color: #fafafa; margin: 0;">🔍 AI 異常検知</h3>
            <p style="color: #94a3b8; margin: 0.25rem 0 0 0; font-size: 0.9rem;">
                Isolation Forest による「セリクラ反発」と「天井圏」を自動検知
            </p>
        </div>
        """,
            unsafe_allow_html=True,
        )
    
    with col2:
        refresh = st.button("🔄 更新", use_container_width=True)
    
    # Fetch data
    with st.spinner("AI 異常検知を実行中..."):
        df = fetch_anomaly_data()
    
    if df is None or df.empty:
        render_empty_state(
            title="データが利用できません",
            message="market-base でデータを収集し、distribution を実行してください。",
            icon="📭",
        )
        return
    
    latest_date = df["trade_date"].iloc[0]
    st.info(f"📅 **基準日**: {latest_date} (全 {len(df):,} 銘柄からスクリーニング完了)")
    
    st.divider()
    
    # Signal summary
    section_header(
        title="シグナル内訳",
        subtitle="検出されたシグナルの種類と数",
        icon="📊",
        show_divider=True,
    )
    
    # Calculate signal counts
    buy_signals = df[df["signal"].str.contains("🟢", na=False)]
    sell_signals = df[df["signal"].str.contains("🔴", na=False)]
    normal_signals = df[df["signal"] == "⚪️ NORMAL"]
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.metric(
            label="🟢 買いシグナル",
            value=f"{len(buy_signals):,}",
            delta=f"{len(buy_signals) / len(df) * 100:.1f}%" if len(df) > 0 else None,
        )
    
    with col2:
        st.metric(
            label="🔴 売りシグナル",
            value=f"{len(sell_signals):,}",
            delta=f"{len(sell_signals) / len(df) * 100:.1f}" if len(df) > 0 else None,
        )
    
    with col3:
        st.metric(
            label="⚪️ 観察",
            value=f"{len(normal_signals):,}",
            delta=f"{len(normal_signals) / len(df) * 100:.1f}" if len(df) > 0 else None,
        )
    
    st.divider()
    
    # Interactive Charts
    section_header(
        title="インタラクティブ分析",
        subtitle="チャートをクリックして詳細を確認",
        icon="📈",
        show_divider=True,
    )
    
    # Create tabs for different chart views
    tab1, tab2, tab3 = st.tabs(["🗺️ 異常検知マップ", "📊 スコア分布", "🔥 ヒートマップ"])
    
    with tab1:
        st.markdown(
            """
        <div style="margin-bottom: 1rem;">
            <p style="color: #94a3b8; font-size: 0.9rem;">
                各銘柄のボラティリティと AI 異常スコアの関係を表示。色はシグナルの種類を示します。
            </p>
        </div>
        """,
            unsafe_allow_html=True,
        )
        
        fig = render_anomaly_scatter(
            df,
            x_col="volatility",
            y_col="anomaly_score",
            color_col="signal",
            title="",
            height=500,
        )
        st.plotly_chart(fig, use_container_width=True)
    
    with tab2:
        st.markdown(
            """
        <div style="margin-bottom: 1rem;">
            <p style="color: #94a3b8; font-size: 0.9rem;">
                AI 異常スコアの分布を表示。右に行くほど異常度が高いことを示します。
            </p>
        </div>
        """,
            unsafe_allow_html=True,
        )
        
        fig = render_score_distribution(
            df,
            score_col="anomaly_score",
            title="",
            height=400,
        )
        st.plotly_chart(fig, use_container_width=True)
    
    with tab3:
        st.markdown(
            """
        <div style="margin-bottom: 1rem;">
            <p style="color: #94a3b8; font-size: 0.9rem;">
                業種別のシグナル分布をヒートマップで表示。
            </p>
        </div>
        """,
            unsafe_allow_html=True,
        )
        
        if "industry" in df.columns:
            fig = render_signal_heatmap(
                df,
                industry_col="industry",
                signal_col="signal",
                value_col="anomaly_score",
                title="",
                height=500,
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("業種データが利用できません。")
    
    st.divider()
    
    # Signal details
    section_header(
        title="シグナル詳細",
        subtitle="条件に合致する銘柄リスト",
        icon="📋",
        show_divider=True,
    )
    
    # Get signal params from strategy
    signal_params = strategy.get("signal_params", {}) if strategy else {}
    active_signals = []
    
    for sig_key, sig_cfg in signal_params.items():
        label = sig_cfg.get("label", f"💡 {sig_key}")
        active_signals.append({"key": sig_key, "label": label, "config": sig_cfg})
    
    if not active_signals:
        st.warning("この戦略には有効なシグナル設定がありません。")
        return
    
    # Display signals by type
    for sig in active_signals:
        label = sig["label"]
        display_df = df[df["signal"] == label].sort_values("anomaly_score", ascending=False)
        
        # Create expandable section for each signal type
        with st.expander(
            f"{label} ({len(display_df):,} 銘柄)",
            expanded=(len(display_df) > 0),
        ):
            if display_df.empty:
                st.info(f"現在、{label} の条件に合致する銘柄はありません。")
            else:
                # Show summary stats
                col1, col2, col3 = st.columns(3)
                
                with col1:
                    st.metric(
                        "平均 AI スコア",
                        f"{display_df['anomaly_score'].mean():.1f}",
                    )
                
                with col2:
                    st.metric(
                        "平均ボラティリティ",
                        f"{display_df['volatility'].mean():.4f}",
                    )
                
                with col3:
                    st.metric(
                        "平均価格変動",
                        f"{(display_df['price_change_pct'].mean() * 100):.2f}%",
                    )
                
                st.divider()
                
                # Display table
                render_signal_table(display_df)
    
    # Strategy parameters expander
    if strategy:
        st.divider()
        
        with st.expander("🛠 戦略パラメータの詳細"):
            col1, col2, col3 = st.columns(3)
            
            with col1:
                st.markdown("**📊 特徴量設定**")
                feature_params = strategy.get("feature_params", {})
                for k, v in feature_params.items():
                    st.caption(f"{k}: `{v}`")
            
            with col2:
                st.markdown("**🤖 モデル設定**")
                model_params = strategy.get("model_params", {})
                for k, v in model_params.items():
                    st.caption(f"{k}: `{v}`")
            
            with col3:
                st.markdown("**🧪 バックテスト設定**")
                backtest_params = strategy.get("backtest_params", {})
                if backtest_params:
                    for k, v in backtest_params.items():
                        st.caption(f"{k}: `{v}`")
