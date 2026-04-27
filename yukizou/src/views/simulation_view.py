import streamlit as st
import pandas as pd
import json
from pathlib import Path
from datetime import datetime, timedelta
import sys

# プロジェクトルートをパスに追加
project_root = Path(__file__).resolve().parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.append(str(project_root))

from src.core.anomaly_engine import AnomalyEngine
from src.core.strategy_advisor import StrategyAdvisor
from src.views.components import render_strategy_header

# 戦略を anomaly_v1 に固定
STRATEGY_NAME = "anomaly_v1"

def filter_signals(df):
    """同一銘柄が複数ある場合の重複排除"""
    if df.empty: return df
    return df.sort_values('anomaly_score', ascending=False).drop_duplicates('ts_code')

def render_simulation_view():
    if 'last_results' not in st.session_state:
        st.session_state.last_results = pd.DataFrame()
    if 'target_date_int' not in st.session_state:
        st.session_state.target_date_int = None
    if 'selected_ticker' not in st.session_state:
        st.session_state.selected_ticker = None
    if 'original_signals' not in st.session_state:
        st.session_state.original_signals = pd.DataFrame()

    st.title("🧪 AI戦略アドバイザー (シミュレーション)")
    st.markdown("""
    過去の特定時点に「タイムトラベル」し、AIが検知した異常値を**「過去10年・全期間の統計データ」**と照合して、最適な投資判断を提案します。
    """)

    db_path = str(project_root.parent / "shared_data" / "raw.duckdb")
    advisor = StrategyAdvisor(project_root / "data" / "backtest_results")

    # 戦略メタデータを固定で読み込み表示
    strategy_path = project_root / "config" / "strategies" / f"{STRATEGY_NAME}.json"
    with open(strategy_path, "r", encoding="utf-8") as f:
        strategy_data = json.load(f)
    render_strategy_header(strategy_data)

    # 基準日選択のみ
    check_date = st.date_input("シミュレーション基準日", value=datetime.now() - timedelta(days=7))
    target_date_int = int(check_date.strftime("%Y%m%d"))

    if st.button("AI分析 & バックテスト照合"):
        engine = AnomalyEngine(db_path, strategy_name=STRATEGY_NAME)

        with st.spinner(f"{target_date_int} 時点の市場を分析中..."):
            results_df = engine.fetch_latest_anomalies(target_date=target_date_int)

            if results_df.empty:
                st.error("指定された日のデータが見つかりません。営業日かどうか確認してください。")
                return

            # シグナルが出た銘柄のみ抽出
            signals = results_df[results_df['signal'] != "⚪️ NORMAL"].copy()

            if signals.empty:
                st.info("その日にシグナル（異常値）は点灯しませんでした。別の日にちを選んでみてください。")
                return

            # 業界情報を取得するために DuckDB で JOIN
            import duckdb
            con = duckdb.connect(db_path, read_only=True)

            # 重複排除
            signals = filter_signals(signals)
            ts_codes = signals['ts_code'].unique().tolist()

            if ts_codes:
                ts_codes_str = ",".join([f"'{c}'" for c in ts_codes])
                info_df = con.execute(f"SELECT DISTINCT ts_code, name, industry FROM stock_basic WHERE ts_code IN ({ts_codes_str})").df()
                signals = signals.merge(info_df, on='ts_code', how='left')

            advisor_results = []
            for _, row in signals.iterrows():
                industry_key = row['industry'] if pd.notna(row['industry']) else "全部"
                rec = advisor.get_recommendation(industry_key, row['total_mv'], row['signal'])

                stat_10y = f"PF {rec['10y']['pf']} ({rec['10y']['period']})" if rec and rec['10y'] else "なし"
                stat_full = f"PF {rec['full']['pf']} ({rec['full']['period']})" if rec and rec['full'] else "なし"

                pf_10y = 0.0
                if rec and rec['10y']:
                    try:
                        pf_val = str(rec['10y']['pf']).lower()
                        pf_10y = 999.0 if pf_val == 'inf' else float(rec['10y']['pf'])
                    except: pass

                action = "⚪️ 観察"
                if pf_10y >= 2.0: action = "🔴 強力売り" if "売り" in row['signal'] else "🟢 強力買い"
                elif pf_10y >= 1.5: action = "🔴 売り" if "売り" in row['signal'] else "🟢 買い"

                advisor_results.append({
                    "Ticker": row['ts_code'],
                    "名称": row['name'],
                    "業種": row['industry'],
                    "AIスコア": round(row['anomaly_score'], 1),
                    "10年実績": stat_10y,
                    "全期間実績": stat_full,
                    "統合推奨": action
                })

            con.close()

            res_df = pd.DataFrame(advisor_results).drop_duplicates(subset=['Ticker'])
            st.session_state.last_results = res_df
            st.session_state.target_date_int = target_date_int
            # 元のsignalsデータを保存（total_mvを含む）
            st.session_state.original_signals = signals

            st.success(f"点灯シグナル: {len(res_df)} 銘柄を検出し、バックテスト統計と照合しました。")
            
            # 銘柄リストをインタラクティブに表示
            st.markdown("### 📋 検出された銘柄リスト")
            st.markdown("以下の銘柄をクリックして詳細情報を表示できます:")
            
            # データフレームを表示（選択可能な形式で）
            st.dataframe(res_df, width='stretch', hide_index=True)
            
            # クイック選択用のボタン
            st.markdown("#### 🔍 クイック選択")
            cols = st.columns(4)
            for idx, ticker in enumerate(res_df['Ticker'].head(8)):
                with cols[idx % 4]:
                    if st.button(f"{ticker}", key=f"btn_{ticker}"):
                        st.session_state.selected_ticker = ticker
                        st.rerun()

    # 銘柄詳細情報表示セクション (結果がある時のみ)
    if not st.session_state.last_results.empty:
        st.markdown("---")
        st.markdown("### 📊 銘柄別詳細情報")
        
        # 銘柄選択 (クリック可能なリンク風に表示)
        ticker_list = st.session_state.last_results['Ticker'].tolist()
        
        # ボタンクリックで選択された銘柄があればそれをデフォルト値に
        default_index = 0
        if st.session_state.selected_ticker and st.session_state.selected_ticker in ticker_list:
            default_index = ticker_list.index(st.session_state.selected_ticker)
        
        selected_ticker = st.selectbox("詳細を表示する銘柄を選択", ticker_list, index=default_index)
        
        # 選択が変更されたらセッション状態を更新
        if selected_ticker != st.session_state.selected_ticker:
            st.session_state.selected_ticker = selected_ticker
        
        if selected_ticker:
            # 選択された銘柄の基本情報を取得
            selected_row = st.session_state.last_results[st.session_state.last_results['Ticker'] == selected_ticker].iloc[0]
            
            # 基本情報表示
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("銘柄コード", selected_ticker)
            with col2:
                st.metric("名称", selected_row['名称'])
            with col3:
                st.metric("業種", selected_row['業種'])
            
            # 時価総額情報を取得 (保存されたsignalsデータから)
            total_mv = None
            if not st.session_state.original_signals.empty:
                ticker_signals = st.session_state.original_signals[
                    st.session_state.original_signals['ts_code'] == selected_ticker
                ]
                if not ticker_signals.empty:
                    total_mv = ticker_signals.iloc[0]['total_mv']
            
            if total_mv is not None:
                st.metric("時価総額 (基準日)", f"{total_mv:,.0f} 万元")
            else:
                st.warning("時価総額情報が取得できませんでした")
            
            # バックテスト統計情報を取得
            industry_key = selected_row['業種'] if pd.notna(selected_row['業種']) else "全部"
            
            # シグナルタイプを判定
            signal_type = None
            if "🔴" in selected_row['統合推奨'] or "売り" in selected_row['統合推奨']:
                signal_type = "順張り売り(Short)"
            elif "🟢" in selected_row['統合推奨'] or "買い" in selected_row['統合推奨']:
                signal_type = "逆張り買い(Long)"
            
            if signal_type:
                rec = advisor.get_recommendation(industry_key, total_mv if 'total_mv' in locals() else 0, signal_type)
                
                if rec and rec['10y'] and rec['full']:
                    st.markdown("---")
                    st.markdown("#### 📈 バックテスト統計")
                    
                    # 10年統計
                    col1, col2 = st.columns(2)
                    with col1:
                        st.markdown("**10年統計**")
                        st.metric("保留期間", rec['10y']['period'])
                        st.metric("総取引数", f"{rec['10y']['count']:,}")
                        st.metric("勝率", f"{rec['10y']['win_rate']}%")
                        st.metric("平均リターン", f"{rec['10y']['avg_ret']}%")
                        st.metric("PF", rec['10y']['pf'])
                        st.metric("最大DD", f"{rec['10y']['max_dd']}%")
                        st.metric("シャープレシオ", rec['10y']['sharpe'])
                    
                    with col2:
                        st.markdown("**全期間統計**")
                        st.metric("保留期間", rec['full']['period'])
                        st.metric("総取引数", f"{rec['full']['count']:,}")
                        st.metric("勝率", f"{rec['full']['win_rate']}%")
                        st.metric("平均リターン", f"{rec['full']['avg_ret']}%")
                        st.metric("PF", rec['full']['pf'])
                        st.metric("最大DD", f"{rec['full']['max_dd']}%")
                        st.metric("シャープレシオ", rec['full']['sharpe'])
                else:
                    st.warning("この銘柄のバックテスト統計情報が見つかりませんでした。")

if __name__ == "__main__":
    render_simulation_view()
