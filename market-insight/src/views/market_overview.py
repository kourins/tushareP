"""
src/views/market_overview.py
============================
マーケット概況（売買代金ランキング）ビュー
"""

import streamlit as st
import pandas as pd
from src.core.openclaw_client import call_openclaw

# ─────────────────────────────────────────
# 決算発表銘柄リスト取得プロンプト
# ─────────────────────────────────────────
_EARNINGS_PROMPT = (
    "tushareAPIを利用して、3/1〜3/10の決算発表銘柄リストを出してください。コメントなし"
)

def _render_openclaw_section():
    """OpenClaw API 呼び出しセクション: 銘柄リストボタン"""
    col_btn, col_spacer = st.columns([2, 8])
    with col_btn:
        clicked = st.button("📋 銘柄リスト", type="primary", width='stretch')

    if clicked:
        with st.spinner("🤖 OpenClaw で決算発表銘柄を取得中..."):
            try:
                result_md = call_openclaw(_EARNINGS_PROMPT)
                st.session_state["earnings_result"] = result_md
            except RuntimeError as e:
                st.session_state["earnings_result"] = None
                st.error(f"❌ {e}")

    # 結果があれば表示（ボタンを押した後もリロードで残る）
    if st.session_state.get("earnings_result"):
        with st.expander("📊 決算発表銘柄リスト（3/1〜3/10）", expanded=True):
            st.markdown(st.session_state["earnings_result"])


def render_market_overview(df: pd.DataFrame, lang: str = "ja"):
    """
    売買代金10億元超の銘柄リストを表示する。
    """
    # ─── OpenClaw 銘柄リストボタン ───
    _render_openclaw_section()
    if df.empty:
        st.warning("条件に合致する銘柄が見つかりませんでした。" if lang == "ja" else "No stocks found matching the criteria.")
        return

    st.subheader("🔥 売買代金10億元超の銘柄 (最新日)" if lang == "ja" else "🔥 Stocks with Turnover > 1B RMB (Latest)")

    # 表示用のフォーマット調整
    display_df = df.copy()
    display_df['amount_display'] = display_df['amount'].apply(lambda x: f"{x:,.2f}億")
    
    # カラム名の日本語化/国際化
    col_map = {
        "ts_code": "コード",
        "name": "銘柄名",
        "industry": "業種",
        "market": "市場",
        "adj_close": "終値",
        "vol": "出来高",
        "amount_display": "売買代金(元)",
        "turnover_rate": "回転率(%)"
    } if lang == "ja" else {
        "ts_code": "Code",
        "name": "Name",
        "industry": "Industry",
        "market": "Market",
        "adj_close": "Price",
        "vol": "Volume",
        "amount_display": "Amount",
        "turnover_rate": "Turnover(%)"
    }

    # 必要なカラムだけ抽出してリネーム
    cols_to_show = ["ts_code", "name", "industry", "market", "adj_close", "vol", "amount_display", "turnover_rate"]
    renamed_df = display_df[cols_to_show].rename(columns=col_map)
    
    st.info("✅ 行を選択すると詳細画面に移動します。" if lang == "ja" else "✅ Select a row to view stock details.")

    # 選択イベントの処理
    selection = st.dataframe(
        renamed_df,
        width='stretch',
        hide_index=True,
        on_select="rerun",
        selection_mode="single-row",
        height=750
    )

    # 選択された場合の処理
    if selection and selection.get("selection", {}).get("rows"):
        idx = selection["selection"]["rows"][0]
        selected_row = display_df.iloc[idx]
        st.session_state["selected_code"] = selected_row["ts_code"]
        st.session_state["current_page"] = "stock_detail"
        st.rerun()

    st.caption(f"Total: {len(df)} stocks found.")
