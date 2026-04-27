"""
market-insight / app.py
=======================
中国株式分析 Web ダッシュボード エントリーポイント

Usage:
    cd market-insight
    python -m streamlit run app.py
"""
import streamlit as st
import pandas as pd
from typing import Optional, Tuple
from datetime import date, timedelta
from pathlib import Path
import json
# ページ基本設定（なるべく最初に呼ぶ）
st.set_page_config(
    page_title="Market Insight - China Stock Analysis",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# ==========================================
# ダークモード用 CSS インジェクション
# ==========================================
def _inject_dark_css():
    """
    ヘッダーおよびウィジェットの余白を詰め、ダークモード用のスタイルを適用する。
    """
    st.markdown("""
    <style>
    /* ======= 全体ベース ======= */
    html, body, [data-testid="stApp"] {
        background-color: #0e1117;
        color: #fafafa;
    }
    
    /* 余白を詰める (ヘッダーが見切れないように調整) */
    .block-container {
        padding-top: 3.5rem !important;
        padding-bottom: 1rem !important;
    }

    /* ======= st.metric カード ======= */
    [data-testid="stMetric"] {
        background-color: #1a1d27;
        border: 1px solid #2d3347;
        border-radius: 10px;
        padding: 14px 16px;
    }
    [data-testid="stMetric"] label {
        color: #a0aec0 !important;
        font-size: 0.82rem;
        font-weight: 600;
        letter-spacing: 0.04em;
    }
    [data-testid="stMetricValue"] {
        color: #fafafa !important;
        font-size: 1.35rem !important;
        font-weight: 700 !important;
    }
    [data-testid="stMetricDelta"] {
        font-size: 0.85rem !important;
        font-weight: 600 !important;
    }
    /* deltaの形: 小数点以下のテキストまで白に */
    [data-testid="stMetricDelta"] svg { visibility: visible !important; }

    /* ======= サイドバー (ほとんど使わない) ======= */
    [data-testid="stSidebar"] {
        background-color: #13151f;
        border-right: 1px solid #2d3347;
    }
    [data-testid="stSidebar"] * { color: #fafafa !important; }

    /* ======= タブ ======= */
    [data-baseweb="tab-list"] {
        background-color: #13151f;
        border-radius: 8px;
        padding: 2px;
    }
    [data-baseweb="tab"] {
        color: #a0aec0 !important;
        font-weight: 600;
    }
    [aria-selected="true"][data-baseweb="tab"] {
        color: #fafafa !important;
        background-color: #1e2235;
        border-radius: 6px;
    }

    /* ======= expander ======= */
    [data-testid="stExpander"] {
        background-color: #1a1d27;
        border: 1px solid #2d3347;
        border-radius: 8px;
    }

    /* ======= 一般テキスト / ヘッダ ======= */
    h1, h2, h3, h4, h5, h6 { color: #fafafa !important; }
    p, li, span, div { color: #e2e8f0; }

    /* ======= データフレーム ======= */
    [data-testid="stDataFrame"] {
        background-color: #1a1d27;
        border-radius: 8px;
    }
    
    /* Widgetのラベルを小さくして行間を詰める */
    label[data-testid="stWidgetLabel"] p {
        font-size: 0.8rem !important;
        font-weight: 600 !important;
        color: #a0aec0 !important;
        margin-bottom: -5px !important;
    }
    
    /* Selectboxなどの高さを抑える */
    [data-testid="stSelectbox"], [data-testid="stDateInput"] {
        margin-bottom: -10px !important;
    }
    </style>
    """, unsafe_allow_html=True)


# db_clientをインポート（データアクセス層）
try:
    from src.core import db_client
except ImportError:
    st.error("Error: src/core/db_client.py へのパスが通っていません。market-insight直下で実行してください。")
    st.stop()

# ==========================================
# ヘッダー: ナビゲーション
# ==========================================
def render_header(show_info: bool = True):
    # 銘柄マスタを取得
    with st.spinner("データをロード中..."):
        d_min, d_max = db_client.get_date_range()

    if not d_max:
        st.error("データが見つかりません。DBを確認してください。")
        return None, None, "ja"

    # --- ヘッダーレイアウト ---
    with st.container():
        if show_info:
            st.info(f"💡 取引日: **{d_max}** (売買代金10億元超を抽出)")

    # 4. 言語 (サイドバーに移動)
    with st.sidebar:
        st.divider()
        lang_opts = {"JP": "ja", "EN": "en", "CN": "zh"}
        # セッション状態から初期値を取得
        default_lang_key = "JP"
        if 'lang' in st.session_state:
            for k, v in lang_opts.items():
                if v == st.session_state['lang']:
                    default_lang_key = k
                    break
        
        selected_lang_key = st.selectbox("🌐 Language", options=list(lang_opts.keys()), index=list(lang_opts.keys()).index(default_lang_key))
        lang = lang_opts[selected_lang_key]
        st.session_state['lang'] = lang

    return d_min, d_max, lang


# ==========================================
# サイドバー ナビゲーション
# ==========================================
def render_sidebar_nav():
    """サイドバー左にページ選択ボタンを表示"""
    with st.sidebar:
        st.markdown("<h2 style='color:#00c9a7; margin-bottom:0;'>🔭 Market Insight</h2>", unsafe_allow_html=True)
        st.markdown("<p style='color:#64748b; font-size:0.8rem; margin-top:0;'>China Stock Analysis Dashboard</p>", unsafe_allow_html=True)
        st.divider()
        
        # ページ遷移ボタン
        if st.button("🏠 マーケット概況", width='stretch'):
            st.session_state["current_page"] = "overview"
            st.session_state["selected_code"] = None
            st.query_params.clear()
            st.rerun()
            
        if st.button("🔍 銘柄スクリーニング", width='stretch'):
            st.session_state["current_page"] = "screening"
            st.session_state["selected_code"] = None
            st.query_params.clear()
            st.rerun()

        # 詳細画面が表示されている時のみ、現在選択中の銘柄を表示
        if st.session_state.get("selected_code"):
            st.divider()
            st.info(f"📊 選択中: **{st.session_state['selected_code']}**")
            # 新画面への切り替えトグル
            st.session_state["use_new_layout"] = st.sidebar.toggle("✨ 新デザイン (Snapshot)", value=st.session_state.get("use_new_layout", True))

# ==========================================
# メイン画面ビュー
# ==========================================
def main():
    # セッション状態の初期化
    if "current_page" not in st.session_state:
        st.session_state["current_page"] = "overview"
    if "selected_code" not in st.session_state:
        st.session_state["selected_code"] = None

    # URLパラメータからの復元 (直リンク対応)
    query_params = st.query_params
    if "code" in query_params and not st.session_state["selected_code"]:
        st.session_state["selected_code"] = query_params["code"]
        st.session_state["current_page"] = "stock_detail"

    # ダーク CSS は強制適用
    _inject_dark_css()

    # ── サイドバー ナビゲーション ──
    render_sidebar_nav()

    # ヘッダー情報の取得 (共通)
    show_info = (st.session_state["current_page"] != "stock_detail")
    start_date, end_date, lang = render_header(show_info=show_info)

    if not end_date:
        return

    # ── ページルーティング ──
    page = st.session_state["current_page"]

    if page == "overview":
        from src.views.market_overview import render_market_overview
        df_top = db_client.get_top_stocks_by_amount(min_amount=1e9)
        render_market_overview(df_top, lang=lang)

    elif page == "screening":
        from src.views.screening_view import render_screening_view
        render_screening_view()

    elif page == "stock_detail":
        from src.views.stock_analysis import render_stock_analysis_view
        code = st.session_state["selected_code"]
        if code:
            if st.session_state.get("use_new_layout"):
                from src.views.stock_v2 import render_stock_v2_view
                render_stock_v2_view(ts_code=code, lang=lang)
            else:
                render_stock_analysis_view(
                    ts_code=code,
                    start_date=start_date,
                    end_date=end_date,
                    lang=lang,
                    name=query_params.get("name"),
                    industry=query_params.get("industry")
                )
        else:
            st.warning("銘柄が選択されていません。TOPまたはスクリーニングから選択してください。")
            if st.button("概況に戻る"):
                st.session_state["current_page"] = "overview"
                st.rerun()


if __name__ == "__main__":
    main()
