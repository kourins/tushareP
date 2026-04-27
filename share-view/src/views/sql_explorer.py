"""
share-view / src/views/sql_explorer.py
========================================
SQL クエリ実行ビュー
"""
import re
import streamlit as st
import pandas as pd
from src import db_client


def _has_limit(sql: str) -> bool:
    """SQL に LIMIT 句が含まれているか簡易チェック"""
    return bool(re.search(r'\bLIMIT\b', sql, re.IGNORECASE))


def _on_table_select():
    """テーブル選択時に SQL 入力欄を自動更新するコールバック"""
    tbl = st.session_state.get("table_select_box")
    if tbl and tbl != "(テーブルを選択)":
        new_sql = f"SELECT * FROM {tbl}\n;"
        st.session_state["sql_input"] = new_sql
        st.session_state["sql_text_area"] = new_sql


def _on_clear():
    """クリアボタンのコールバック（on_click で呼ばれるため描画前に実行される）"""
    st.session_state["sql_text_area"] = "-- SQL を入力してください\nSELECT 1;"
    st.session_state["sql_input"] = ""
    st.session_state["table_select_box"] = "(テーブルを選択)"


def render():
    st.header("🗄️ SQL Explorer")
    st.caption("DuckDB テーブルに対して任意の SQL を実行し、結果を確認できます。")

    # ---------------------------------------------------------
    # サイドバー: DB 選択 & 最大取得行数
    # ---------------------------------------------------------
    with st.sidebar:
        st.markdown("---")
        st.subheader("🗃️ データベース")
        db_name = st.selectbox(
            "DB を選択",
            options=list(db_client.DB_PATHS.keys()),
            label_visibility="collapsed",
            key="db_select_box",
        )

        st.markdown("**⚙️ 最大取得行数**")
        max_rows = st.select_slider(
            "最大取得行数",
            options=[100, 500, 1_000, 5_000, 10_000, 50_000, 100_000, 500_000],
            value=st.session_state.get("max_rows_slider", 500),
            label_visibility="collapsed",
            format_func=lambda x: f"{x:,} 行",
            key="max_rows_slider",
        )
        st.caption("LIMIT 未指定の場合、自動で追加されます。")

    # ---------------------------------------------------------
    # メインエリア: テーブル選択プルダウン
    # ---------------------------------------------------------
    with st.spinner("テーブルをロード中..."):
        tables = db_client.get_tables(db_name)

    table_options = ["(テーブルを選択)"] + tables

    col_sel, col_spacer = st.columns([3, 7])
    with col_sel:
        st.selectbox(
            "📋 テーブルを選択",
            options=table_options,
            key="table_select_box",
            on_change=_on_table_select,
        )

    # ---------------------------------------------------------
    # SQL 入力欄
    # value= と session_state の競合を避けるため、キーの初期化で制御する
    # ---------------------------------------------------------
    if "sql_text_area" not in st.session_state:
        st.session_state["sql_text_area"] = "-- SQL を入力してください\nSELECT 1;"

    sql = st.text_area(
        "SQL",
        height=200,
        key="sql_text_area",
        placeholder="SELECT * FROM table_name LIMIT 500;",
        label_visibility="collapsed",
    )
    # sql_input は実行時に参照するための追跡用
    st.session_state["sql_input"] = sql

    col_run, col_clear, col_spacer2 = st.columns([1, 1, 8])
    run_clicked = col_run.button("▶ 実行", type="primary", width="stretch")
    col_clear.button("🗑 クリア", on_click=_on_clear, width="stretch")

    # ---------------------------------------------------------
    # クエリ実行 & 結果表示
    # ---------------------------------------------------------
    if run_clicked:
        if not sql.strip():
            st.warning("SQL を入力してください。")
        else:
            # LIMIT が無い SELECT には自動で付与
            effective_sql = sql.strip()
            auto_limited = False
            if re.match(r'^\s*SELECT\b', effective_sql, re.IGNORECASE) and not _has_limit(effective_sql):
                effective_sql = effective_sql.rstrip(";").rstrip()
                effective_sql += f"\nLIMIT {max_rows};"
                auto_limited = True

            if auto_limited:
                st.info(f"⚠️ LIMIT 句が検出されなかったため、自動で `LIMIT {max_rows:,}` を追加しました。")

            try:
                with st.spinner("クエリを実行中..."):
                    df, elapsed = db_client.execute_query(db_name, effective_sql)

                # 結果メタ情報
                #c1, c2, c3 = st.columns(3)
                #c1.metric("行数", f"{len(df):,}")
                #c2.metric("列数", f"{len(df.columns):,}")
                #c3.metric("実行時間", f"{elapsed:.3f} 秒")

                # ソート可能なデータフレーム表示
                st.dataframe(
                    df,
                    width="stretch",
                    height=500,
                )

                # CSV ダウンロード
                csv_bytes = df.to_csv(index=False).encode("utf-8-sig")
                st.download_button(
                    label="⬇️ CSV ダウンロード",
                    data=csv_bytes,
                    file_name="query_result.csv",
                    mime="text/csv",
                )
            except Exception as e:
                st.error(f"❌ クエリエラー:\n```\n{e}\n```")
