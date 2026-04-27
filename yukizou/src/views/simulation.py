"""
Simulation View
Time-travel backtesting and scenario analysis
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
from src.views.components.cards import render_metric_row
from src.views.components.tables import render_signal_table
from src.core.anomaly_engine import AnomalyEngine
from src.core.strategy_advisor import StrategyAdvisor


def fetch_simulation_data(target_date: int):
    """Fetch simulation data for a specific date"""
    db_path = str(project_root.parent / "shared_data" / "raw.duckdb")
    
    try:
        engine = AnomalyEngine(db_path, strategy_name="anomaly_v1")
        df = engine.fetch_latest_anomalies(target_date=target_date)
        
        if df is None or df.empty:
            return None, None
        
        # Add industry info
        import duckdb
        con = duckdb.connect(db_path, read_only=True)
        
        ts_codes = df["ts_code"].unique().tolist()
        
        if ts_codes:
            ts_codes_str = ",".join([f"'{c}'" for c in ts_codes])
            info_df = con.execute(
                f"SELECT DISTINCT ts_code, name, industry, total_mv FROM stock_basic WHERE ts_code IN ({ts_codes_str})"
            ).df()
            df = df.merge(info_df, on="ts_code", how="left")
        
        con.close()
        
        # Get advisor recommendations
        advisor = StrategyAdvisor(project_root / "data" / "backtest_results")
        
        results = []
        for _, row in df.iterrows():
            if row["signal"] == "⚪️ NORMAL":
                continue
            
            industry_key = row["industry"] if pd.notna(row.get("industry")) else "全部"
            rec = advisor.get_recommendation(industry_key, row.get("total_mv", 0), row["signal"])
            
            stat_10y = f"PF {rec['10y']['pf']} ({rec['10y']['period']})" if rec and rec.get("10y") else "なし"
            stat_full = f"PF {rec['full']['pf']} ({rec['full']['period']})" if rec and rec.get("full") else "なし"
            
            pf_10y = 0.0
            if rec and rec.get("10y"):
                try:
                    pf_val = str(rec["10y"]["pf"]).lower()
                    pf_10y = 999.0 if pf_val == "inf" else float(rec["10y"]["pf"])
                except:
                    pass
            
            action = "⚪️ 観察"
            if pf_10y >= 2.0:
                action = "🔴 強力売り" if "売り" in row["signal"] else "🟢 強力買い"
            elif pf_10y >= 1.5:
                action = "🔴 売り" if "売り" in row["signal"] else "🟢 買い"
            
            results.append({
                "ts_code": row["ts_code"],
                "name": row.get("name", ""),
                "industry": row.get("industry", ""),
                "signal": row["signal"],
                "anomaly_score": row["anomaly_score"],
                "total_mv": row.get("total_mv", 0),
                "stat_10y": stat_10y,
                "stat_full": stat_full,
                "action": action,
            })
        
        return df, pd.DataFrame(results)
        
    except Exception as e:
        st.error(f"データの取得に失敗しました：{str(e)}")
        return None, None


def render_simulation_view():
    """Render the simulation view"""
    
    st.markdown(
        """
    <div style="margin-bottom: 1.5rem;">
        <p style="color: #94a3b8; font-size: 0.95rem; line-height: 1.6;">
            過去の特定時点に「タイムトラベル」し、AI が検知した異常値を<strong>「過去 10 年・全期間の統計データ」</strong>と照合して、
            最適な投資判断を提案します。
        </p>
    </div>
    """,
        unsafe_allow_html=True,
    )
    
    # Date selection
    col1, col2 = st.columns([3, 1])
    
    with col1:
        check_date = st.date_input(
            "📅 シミュレーション基準日",
            value=datetime.now() - timedelta(days=7),
            key="sim_date",
        )
    
    with col2:
        run_sim = st.button("🚀 AI 分析実行", use_container_width=True, type="primary")
    
    target_date_int = int(check_date.strftime("%Y%m%d"))
    
    if run_sim:
        with st.spinner(f"{target_date_int} 時点の市場を分析中..."):
            raw_df, results_df = fetch_simulation_data(target_date_int)
            
            if raw_df is None or results_df is None or results_df.empty:
                st.error("指定された日のデータが見つかりません。営業日かどうか確認してください。")
                return
            
            # Store in session state
            st.session_state["sim_results"] = results_df
            st.session_state["sim_raw"] = raw_df
            st.session_state["sim_date"] = target_date_int
        
        st.success(f"点灯シグナル：{len(results_df)} 銘柄を検出し、バックテスト統計と照合しました。")
    
    # Display results if available
    if "sim_results" in st.session_state and st.session_state["sim_results"] is not None:
        results_df = st.session_state["sim_results"]
        
        st.divider()
        
        # Summary stats
        section_header(
            title="シミュレーション結果",
            subtitle=f"基準日：{st.session_state.get('sim_date', 'N/A')}",
            icon="📊",
            show_divider=True,
        )
        
        buy_count = len(results_df[results_df["action"].str.contains("買い", na=False)])
        sell_count = len(results_df[results_df["action"].str.contains("売り", na=False)])
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric(
                label="🟢 買いシグナル",
                value=f"{buy_count:,}",
            )
        
        with col2:
            st.metric(
                label="🔴 売りシグナル",
                value=f"{sell_count:,}",
            )
        
        with col3:
            st.metric(
                label="合計シグナル",
                value=f"{len(results_df):,}",
            )
        
        st.divider()
        
        # Results table
        section_header(
            title="銘柄リスト",
            subtitle="バックテスト統計と統合推奨を表示",
            icon="📋",
            show_divider=True,
        )
        
        # Format for display
        display_df = results_df.copy()
        display_df["AI スコア"] = display_df["anomaly_score"].round(1)
        display_df["10 年実績"] = display_df["stat_10y"]
        display_df["全期間実績"] = display_df["stat_full"]
        
        display_df = display_df[
            ["ts_code", "name", "industry", "signal", "AI スコア", "10 年実績", "全期間実績", "action"]
        ]
        
        display_df = display_df.rename(
            columns={
                "ts_code": "Ticker",
                "name": "名称",
                "industry": "業種",
                "signal": "シグナル",
                "action": "統合推奨",
            }
        )
        
        # Sort by anomaly score
        display_df = display_df.sort_values("AI スコア", ascending=False)
        
        st.dataframe(
            display_df,
            use_container_width=True,
            hide_index=True,
        )
        
        st.divider()
        
        # Detailed view
        section_header(
            title="銘柄詳細",
            subtitle="銘柄を選択して詳細情報を表示",
            icon="🔍",
            show_divider=True,
        )
        
        selected_ticker = st.selectbox(
            "詳細を表示する銘柄を選択",
            options=results_df["ts_code"].tolist(),
            key="sim_ticker_select",
        )
        
        if selected_ticker:
            selected_row = results_df[results_df["ts_code"] == selected_ticker].iloc[0]
            
            col1, col2, col3 = st.columns(3)
            
            with col1:
                st.metric("銘柄コード", selected_ticker)
            
            with col2:
                st.metric("名称", selected_row["name"])
            
            with col3:
                st.metric("業種", selected_row["industry"])
            
            if pd.notna(selected_row.get("total_mv")):
                st.metric("時価総額 (基準日)", f"{selected_row['total_mv']:,.0f} 万元")
            
            # Backtest stats
            st.divider()
            
            st.markdown("#### 📈 バックテスト統計")
            
            col1, col2 = st.columns(2)
            
            with col1:
                st.markdown("**10 年統計**")
                if selected_row["stat_10y"] != "なし":
                    st.info(f"{selected_row['stat_10y']}")
                else:
                    st.warning("データなし")
            
            with col2:
                st.markdown("**全期間統計**")
                if selected_row["stat_full"] != "なし":
                    st.info(f"{selected_row['stat_full']}")
                else:
                    st.warning("データなし")
    else:
        # Initial state - no results yet
        st.divider()
        
        render_empty_state(
            title="シミュレーションを実行してください",
            message="上記で日付を選択し、「AI 分析実行」ボタンをクリックしてください。",
            icon="🧪",
        )
