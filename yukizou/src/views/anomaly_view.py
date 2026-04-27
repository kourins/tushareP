import streamlit as st
import pandas as pd
import json
from pathlib import Path
import sys

# Engine へのパスを追加
project_root = Path(__file__).resolve().parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.append(str(project_root))

from src.views.components import render_strategy_header
from src.core.anomaly_engine import AnomalyEngine

def render_anomaly_view():
    # 戦略JSONを毎回読み込む (キャッシュなし)
    strategy_name = "anomaly_v1"
    strategy_path = project_root / "config" / "strategies" / f"{strategy_name}.json"
    with open(strategy_path, "r", encoding="utf-8") as f:
        strategy = json.load(f)

    render_strategy_header(strategy)

    # データ取得 (キャッシュなし)
    with st.spinner("AI異常検知を実行中... (キャッシュなし)"):
        db_path = str(project_root.parent / "shared_data" / "raw.duckdb")
        engine = AnomalyEngine(db_path, strategy_name=strategy_name)
        df = engine.fetch_latest_anomalies()

    if df is None or df.empty:
        st.warning("対象データが不足しているか、DBにアクセスできません。")
        return

    latest_date = df['trade_date'].iloc[0]
    st.info(f"📅 **基準日**: {latest_date} (全 {len(df):,} 銘柄からスクリーニング完了)")

    # signal_params から動的にシグナルリストを構築
    signal_params = strategy.get('signal_params', {})
    active_signals = []
    for sig_key, sig_cfg in signal_params.items():
        label = sig_cfg.get('label', f"💡 {sig_key}")
        active_signals.append({"key": sig_key, "label": label, "config": sig_cfg})

    def format_df(disp_df):
        out = disp_df[['ts_code', 'anomaly_score', 'price_change_pct', 'volume_zscore', 'volatility']].copy()
        out['anomaly_score'] = out['anomaly_score'].round(1)
        out['price_change_pct'] = (out['price_change_pct'] * 100).round(2).astype(str) + '%'
        out['volume_zscore'] = out['volume_zscore'].round(2)
        out['volatility'] = out['volatility'].round(4)
        out = out.rename(columns={
            'ts_code': 'Ticker',
            'anomaly_score': 'AI異常度 (0-100)',
            'price_change_pct': '前日比',
            'volume_zscore': '出来高Zスコア',
            'volatility': '10日ボラティリティ'
        })
        return out

    if not active_signals:
        st.warning("この戦略には有効なシグナル設定がありません。")
        return

    # カラムレイアウト (2シグナルのみ横並び、それ以外は縦並び)
    if len(active_signals) == 2:
        cols = st.columns(2)
    else:
        cols = [st.container() for _ in active_signals]

    for i, sig in enumerate(active_signals):
        label = sig["label"]
        with cols[i]:
            clean_title = label.replace("🟢 ", "").replace("🔴 ", "").replace("⚪️ ", "").replace("💡 ", "")

            if "🟢" in label:
                st.error(f"### {label}")
                st.markdown("**プロフェッショナル分析: 逆張り反発期待・リバウンド狙い**")
            elif "🔴" in label:
                st.warning(f"### {label}")
                st.markdown("**プロフェッショナル分析: 天井圏警戒・過熱感による反落リスク**")
            else:
                st.info(f"### {label}")

            display_df = df[df['signal'] == label].sort_values("anomaly_score", ascending=False)
            if display_df.empty:
                st.success(f"現在、{clean_title} の条件に合致する銘柄はありません。")
            else:
                st.dataframe(format_df(display_df), width='stretch', hide_index=True)
