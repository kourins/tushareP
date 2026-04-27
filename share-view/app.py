"""
share-view / app.py
====================
データビューアー Streamlit アプリ エントリーポイント

Usage:
    cd share-view
    streamlit run app.py
"""
import streamlit as st

# ページ設定（最初に呼ぶ）
st.set_page_config(
    page_title="Share View - Data Explorer",
    page_icon="🔭",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ==========================================
# CSS インジェクション (teal テーマ強化)
# ==========================================
def _inject_css():
    st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&display=swap');

    html, body, [data-testid="stApp"] {
        background-color: #0b0f19;
        color: #e2e8f0;
        font-family: 'Inter', sans-serif;
    }

    /* ======= サイドバー ======= */
    [data-testid="stSidebar"] {
        background-color: #0d1422;
        border-right: 1px solid #1e2a3a;
    }
    [data-testid="stSidebar"] * { color: #e2e8f0 !important; }

    /* ======= ナビボタン ======= */
    [data-testid="stSidebar"] .stButton button {
        background-color: #111827;
        border: 1px solid #1e293b;
        border-radius: 6px;
        color: #cbd5e1 !important;
        font-size: 0.82rem;
        text-align: left;
        transition: all 0.15s ease;
    }
    [data-testid="stSidebar"] .stButton button:hover {
        background-color: #00c9a714;
        border-color: #00c9a7;
        color: #00c9a7 !important;
    }

    /* ======= metric カード ======= */
    [data-testid="stMetric"] {
        background-color: #111827;
        border: 1px solid #1e293b;
        border-radius: 10px;
        padding: 14px 18px;
    }
    [data-testid="stMetric"] label { color: #64748b !important; font-size: 0.8rem; font-weight: 600; }
    [data-testid="stMetricValue"] { color: #00c9a7 !important; font-size: 1.4rem !important; font-weight: 700 !important; }

    /* ======= データフレーム ======= */
    [data-testid="stDataFrame"] {
        border: 1px solid #1e293b;
        border-radius: 8px;
    }

    /* ======= テキストエリア ======= */
    textarea {
        background-color: #111827 !important;
        color: #e2e8f0 !important;
        border: 1px solid #1e293b !important;
        border-radius: 8px !important;
        font-family: 'JetBrains Mono', 'Fira Code', monospace !important;
        font-size: 0.9rem !important;
    }

    /* ======= ヘッダ ======= */
    h1, h2, h3 { color: #f1f5f9 !important; }
    h1 { border-bottom: 2px solid #00c9a7; padding-bottom: 8px; }

    /* ======= expander ======= */
    [data-testid="stExpander"] {
        background-color: #111827;
        border: 1px solid #1e293b;
        border-radius: 8px;
    }

    /* ======= primary ボタン ======= */
    [data-testid="stBaseButton-primary"] {
        background: linear-gradient(135deg, #00c9a7, #0097a7) !important;
        border: none !important;
        color: #0b0f19 !important;
        font-weight: 700 !important;
    }
    </style>
    """, unsafe_allow_html=True)


# ==========================================
# サイドバー: ビュー選択
# ==========================================
def render_sidebar() -> str:
    st.sidebar.markdown(
        "<h2 style='color:#00c9a7; margin-bottom:4px;'>🔭 Share View</h2>"
        "<p style='color:#64748b; font-size:0.8rem; margin-top:0;'>Data Explorer for shared_data</p>",
        unsafe_allow_html=True,
    )
    st.sidebar.markdown("---")
    st.sidebar.subheader("📌 ビュー選択")
    view = st.sidebar.radio(
        "view",
        options=["🗄️ SQL Explorer", "📂 CSV Viewer"],
        label_visibility="collapsed",
    )
    return view


# ==========================================
# メイン
# ==========================================
def main():
    _inject_css()
    view = render_sidebar()

    if view == "🗄️ SQL Explorer":
        try:
            from src.views import sql_explorer
            sql_explorer.render()
        except Exception as e:
            st.error(f"SQL Explorer の読み込みに失敗しました: {e}")

    elif view == "📂 CSV Viewer":
        try:
            from src.views import csv_viewer
            csv_viewer.render()
        except Exception as e:
            st.error(f"CSV Viewer の読み込みに失敗しました: {e}")


if __name__ == "__main__":
    main()
