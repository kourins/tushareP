import streamlit as st
import pandas as pd
from pathlib import Path
import sys
from datetime import datetime, timedelta

# プロジェクトルートをパスに追加
project_root = Path(__file__).resolve().parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.append(str(project_root))

from src.core.anomaly_engine import AnomalyEngine
from src.core.strategy_advisor import StrategyAdvisor
from src.views.components import render_strategy_header

def render_search_view():
    st.title("🔍 銘柄データ検索（日付指定）")
    st.markdown("指定した日付における銘柄データを検索します。")

    # 日付選択
    target_date = st.date_input("検索日付", value=datetime.now() - timedelta(days=7))
    target_date_int = int(target_date.strftime("%Y%m%d"))

    if st.button("検索"):
        # DBからデータを取得
        db_path = str(project_root.parent / "shared_data" / "raw.duckdb")
        engine = AnomalyEngine(db_path, strategy_name="anomaly_v1")

        with st.spinner(f"{target_date_int} 時点のデータを検索中..."):
            results_df = engine.fetch_latest_anomalies(target_date=target_date_int)

            if results_df.empty:
                st.error("指定された日のデータが見つかりません。営業日かどうか確認してください。")
                return

            # 業界情報を取得するために DuckDB で JOIN
            import duckdb
            con = duckdb.connect(db_path, read_only=True)

            # 重複排除
            ts_codes = results_df['ts_code'].unique().tolist()

            if ts_codes:
                ts_codes_str = ",".join([f"'{c}'" for c in ts_codes])
                info_df = con.execute(f"SELECT DISTINCT ts_code, name, industry FROM stock_basic WHERE ts_code IN ({ts_codes_str})").df()
                results_df = results_df.merge(info_df, on='ts_code', how='left')

            # Advisorを初期化
            advisor = StrategyAdvisor(project_root / "data" / "backtest_results")

            # 検索結果を整形
            search_results = []
            for _, row in results_df.iterrows():
                # Advisorから推奨情報を取得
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

                search_results.append({
                    "Ticker": row['ts_code'],
                    "名称": row['name'],
                    "業種": row['industry'],
                    "AIスコア": round(row['anomaly_score'], 1),
                    "過去10年実績": stat_10y,
                    "全期間実績": stat_full,
                    "総合推奨": action
                })

            con.close()

            # 検索結果をデータフレームに変換
            df_results = pd.DataFrame(search_results)

            # 検索結果の表示
            st.subheader("検索結果：銘柄リスト")
            
            # Tickerと名称をリンク化するために、データフレームをカスタマイズ
            if not df_results.empty:
                # リンク用の列を追加
                df_results['詳細'] = df_results.apply(
                    lambda row: f"[{row['Ticker']}](?code={row['Ticker']}&name={row['名称']}&industry={row['業種']})", 
                    axis=1
                )
                
                # 表示用にリンク列を追加したデータフレームを作成
                display_df = df_results[['詳細', '名称', '業種', 'AIスコア', '過去10年実績', '全期間実績', '総合推奨']].copy()
                display_df = display_df.rename(columns={'詳細': 'Ticker'})
                
                # リンクを正しく表示するためにwriteでHTMLを直接出力
                import io
                buffer = io.StringIO()
                display_df.to_html(buffer, escape=False, index=False)
                html = buffer.getvalue()
                
                # CSSでテーブルをスタイル
                styled_html = f"""
                <div style="overflow-x: auto;">
                <style>
                table {{
                    width: 100%;
                    border-collapse: collapse;
                    margin: 25px 0;
                    font-size: 0.9em;
                    font-family: sans-serif;
                    min-width: 400px;
                    border-radius: 5px 5px 0;
                    overflow: hidden;
                }}
                th, td {{
                    padding: 12px 15px;
                    text-align: left;
                    border-bottom: 1px solid #dddddd;
                }}
                th {{
                    background-color: #f2f2f2;
                    font-weight: bold;
                }}
                tr:nth-of-type(even) {{
                    background-color: #f9f9f9;
                }}
                a {{
                    color: #00c9a7;
                    text-decoration: none;
                }}
                a:hover {{
                    text-decoration: underline;
                }}
                </style>
                {html}
                </div>
                """
                st.write(styled_html, unsafe_allow_html=True)
                
                # 選択機能も提供
                selected_ticker = st.selectbox("詳細を表示する銘柄を選択", df_results['Ticker'].tolist())
                if st.button("詳細ページへ移動"):
                    # 選択された銘柄の詳細ページに移動する処理
                    st.session_state["selected_code"] = selected_ticker
                    st.session_state["current_page"] = "stock_detail"
                    st.rerun()
            else:
                st.dataframe(df_results, width='stretch', hide_index=True)

if __name__ == "__main__":
    render_search_view()