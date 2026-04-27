"""
src/views/screening_view.py
============================
スクリーニングエンジン ビュー（market-insight）

サイドバーで選択されたプロファイルの結果を Streamlit 画面に表示します。
"""

import streamlit as st
import pandas as pd
from pathlib import Path
from typing import Optional
from src.core.screening_engine import ScreeningEngine

# DB パスは screening_engine と同じ解決ロジックを流用
_ENGINE: Optional[ScreeningEngine] = None


def _get_engine() -> ScreeningEngine:
    global _ENGINE
    if _ENGINE is None:
        _ENGINE = ScreeningEngine()
    return _ENGINE


# 列名の日本語マッピング
_COL_LABELS = {
    "trade_date":       "取引日",
    "ts_code":          "コード",
    "symbol":           "シンボル",
    "current_price":    "株価",
    "eps_yoy":          "EPS成長率(%)",
    "roe":              "ROE(%)",
    "relative_return":  "相対強度(%)",
    "inst_count":       "機関投資家数",
    "inst_change":      "機関変化",
    "market_trend":     "市場トレンド",
    "pct_from_high":    "高値比(%)",
    "vol_surge_ratio":  "出来高急増比",
    "stock_1y_return":  "株式1年リターン(%)",
    "days_since_new_high": "新高値経過日",
    "eps_growth_3yr":   "3年EPS成長(%)",
}


def render_screening_view():
    """スクリーニング結果ビューの描画"""
    st.title("📊 銘柄スクリーニング")

    engine = _get_engine()
    profiles = engine.list_profiles()

    if not profiles:
        st.error("スクリーニングプロファイルが読み込めませんでした。")
        return

    # ── プロファイル選択 ──────────────────────────────
    profile_options = {p["name"]: p["id"] for p in profiles}
    selected_name = st.selectbox(
        "投資スタイル",
        options=list(profile_options.keys()),
        key="screening_profile_select",
    )
    selected_id = profile_options[selected_name]

    # 選択中プロファイルの説明
    selected_meta = next(p for p in profiles if p["id"] == selected_id)
    st.caption(f"📌 {selected_meta['description']}  ｜ フィルター: {selected_meta['filter_count']}件  ｜ 最大表示: {selected_meta['limit']}件")

    # ── 実行ボタン ────────────────────────────────────
    col_run, col_clear, _ = st.columns([2, 2, 6])
    with col_run:
        run_clicked = st.button("🔍 スクリーニング実行", type="primary", width='stretch')
    with col_clear:
        if st.button("🗑 結果クリア", width='stretch'):
            if "screening_result" in st.session_state:
                del st.session_state["screening_result"]
                del st.session_state["screening_profile_label"]

    if run_clicked:
        with st.spinner(f"「{selected_name}」でスクリーニング中..."):
            try:
                results = engine.run_screening(profile_id=selected_id)
                st.session_state["screening_result"] = results
                st.session_state["screening_profile_label"] = selected_name
            except FileNotFoundError as e:
                st.error(str(e))
                return
            except ValueError as e:
                st.error(str(e))
                return
            except Exception as e:
                st.error(f"スクリーニングエラー: {e}")
                return

    # ── 結果表示 ──────────────────────────────────────
    if "screening_result" in st.session_state:
        results = st.session_state["screening_result"]
        label   = st.session_state.get("screening_profile_label", "")

        # 結果表示用のデータフレーム準備
        df_display = pd.DataFrame(results)
        
        # 銘柄マスタとの結合 (名称を表示するため)
        from src.core import db_client
        df_basic = db_client.get_stock_list()
        if not df_display.empty and not df_basic.empty:
            df_display = df_display.merge(df_basic[['ts_code', 'name', 'industry']], on='ts_code', how='left')

        # 列名を日本語にマッピング
        df_visible = df_display.rename(columns={k: v for k, v in _COL_LABELS.items() if k in df_display.columns})
        if 'name' in df_visible.columns:
            df_visible = df_visible.rename(columns={'name': '銘柄名'})
        if 'industry' in df_visible.columns:
            df_visible = df_visible.rename(columns={'industry': '業種'})

        # 列の並び替え (コード、銘柄名を先頭に)
        cols = df_visible.columns.tolist()
        first_cols = ['コード', '銘柄名']
        for c in first_cols:
            if c in cols:
                cols.remove(c)
                cols.insert(0, c)
        df_visible = df_visible[cols]

        st.info(f"✅ {len(results)}件 ヒット（行を選択すると詳細画面に移動します）")

        # 選択イベントの処理
        selection = st.dataframe(
            df_visible,
            width='stretch',
            hide_index=True,
            on_select="rerun",
            selection_mode="single-row",
            height=min(600, 50 + len(df_visible) * 36)
        )

        # 選択された場合の処理
        if selection and selection.get("selection", {}).get("rows"):
            idx = selection["selection"]["rows"][0]
            selected_row = df_display.iloc[idx]
            st.session_state["selected_code"] = selected_row["ts_code"]
            st.session_state["current_page"] = "stock_detail"
            st.rerun()

        st.caption(f"データソース: analysis.duckdb / canslim ビュー")
