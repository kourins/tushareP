"""
share-view / src/views/csv_viewer.py
======================================
CSV ファイルビューア
"""
from pathlib import Path
import streamlit as st
import pandas as pd

# shared_data/analysis/ への絶対パス
_CSV_DIR = Path(__file__).resolve().parent.parent.parent.parent / "shared_data" / "analysis"


@st.cache_data(show_spinner=False)
def _load_csv(path: str) -> pd.DataFrame:
    return pd.read_csv(path)


def render():
    st.header("📂 CSV Viewer")
    st.caption("`shared_data/analysis/` 配下の CSV ファイルを表形式で確認できます。")

    # ---------------------------------------------------------
    # CSV ファイル一覧
    # ---------------------------------------------------------
    csv_files = sorted(_CSV_DIR.glob("*.csv"))
    if not csv_files:
        st.warning(f"CSV ファイルが見つかりません: {_CSV_DIR}")
        return

    file_names = [f.name for f in csv_files]
    selected_name = st.selectbox(
        "📄 ファイルを選択",
        options=file_names,
    )
    selected_path = _CSV_DIR / selected_name

    # ---------------------------------------------------------
    # データロード
    # ---------------------------------------------------------
    with st.spinner(f"{selected_name} を読み込み中..."):
        try:
            df = _load_csv(str(selected_path))
        except Exception as e:
            st.error(f"読み込みエラー: {e}")
            return

    # メタ情報
    c1, c2, c3 = st.columns(3)
    c1.metric("行数", f"{len(df):,}")
    c2.metric("列数", f"{len(df.columns):,}")
    c3.metric("ファイルサイズ", f"{selected_path.stat().st_size / 1024:.1f} KB")

    # ---------------------------------------------------------
    # カラムフィルター
    # ---------------------------------------------------------
    with st.expander("🔍 カラムフィルター", expanded=False):
        filter_col = st.selectbox("フィルターするカラムを選択", options=["(なし)"] + list(df.columns))
        if filter_col != "(なし)":
            unique_vals = df[filter_col].dropna().unique().tolist()
            # 値が多い場合はテキスト入力で絞り込む
            if len(unique_vals) <= 200:
                selected_vals = st.multiselect(
                    f"{filter_col} の値を選択",
                    options=sorted(unique_vals, key=str),
                )
                if selected_vals:
                    df = df[df[filter_col].isin(selected_vals)]
            else:
                filter_text = st.text_input(f"{filter_col} で部分一致フィルター")
                if filter_text:
                    df = df[df[filter_col].astype(str).str.contains(filter_text, na=False)]

    st.caption(f"表示行数: **{len(df):,}** 行")

    # ---------------------------------------------------------
    # データフレーム表示
    # ---------------------------------------------------------
    st.dataframe(df, width="stretch", height=550)

    # CSV ダウンロード
    csv_bytes = df.to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        label="⬇️ CSV ダウンロード",
        data=csv_bytes,
        file_name=selected_name,
        mime="text/csv",
    )
