"""
share-view / src/db_client.py
==============================
DuckDB 接続・クエリ実行ユーティリティ
"""
import time
from pathlib import Path
import duckdb
import pandas as pd
import streamlit as st

# shared_data への絶対パス (share-view/ の2階層上)
_BASE = Path(__file__).resolve().parent.parent.parent / "shared_data"

DB_PATHS = {
    "raw.duckdb": _BASE / "raw.duckdb",
    "analysis.duckdb": _BASE / "analysis.duckdb",
}


def _new_conn(db_name: str) -> duckdb.DuckDBPyConnection:
    """新規接続を返す（呼び出し元が必ず close() すること）
    - まず read_only=False を試みる（ATTACH 使用可能）
    - 別プロセスがロック中なら read_only=True にフォールバック
    """
    path = DB_PATHS[db_name]
    if not path.exists():
        raise FileNotFoundError(f"DB ファイルが見つかりません: {path}")
    
    try:
        conn = duckdb.connect(str(path), read_only=False)
    except Exception:
        # 別プロセスが書き込みロックを保持している場合は読み取り専用で接続
        conn = duckdb.connect(str(path), read_only=True)

    # analysis*.duckdb の場合は raw_db を ATTACH する（View参照用）
    if db_name.startswith("analysis"):
        raw_path = DB_PATHS["raw.duckdb"]
        if raw_path.exists():
            try:
                conn.execute(f"ATTACH '{raw_path}' AS raw_db (READ_ONLY)")
            except Exception:
                # 既にアタッチされている場合は無視
                pass
    
    return conn


# ---------------------------------------------------------
# テーブル一覧取得（結果のみキャッシュ）
# ---------------------------------------------------------
@st.cache_data(show_spinner=False, ttl=60)
def get_tables(db_name: str) -> list[str]:
    try:
        conn = _new_conn(db_name)
        try:
            rows = conn.execute("""
                SELECT DISTINCT table_name
                FROM information_schema.tables
                WHERE table_schema = 'main'
                  AND table_catalog = current_catalog()
                ORDER BY table_name
            """).fetchall()
            return [r[0] for r in rows]
        finally:
            conn.close()
    except Exception as e:
        st.error(f"テーブル一覧の取得に失敗しました: {e}")
        return []


# ---------------------------------------------------------
# SQL 実行（毎回新規接続 → ATTACH 等の副作用を持ち越さない）
# ---------------------------------------------------------
def execute_query(db_name: str, sql: str) -> tuple[pd.DataFrame, float]:
    """
    Returns:
        (DataFrame, elapsed_seconds)
    Raises on error.
    """
    conn = _new_conn(db_name)
    try:
        t0 = time.perf_counter()
        df = conn.execute(sql).df()
        elapsed = time.perf_counter() - t0
        return df, elapsed
    finally:
        conn.close()
