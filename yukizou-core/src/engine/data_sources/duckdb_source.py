import duckdb
import os
from contextlib import contextmanager
from typing import Generator, Any, Optional
import pandas as pd
from src.interfaces.data_source import BaseDataSource


class DuckDBSource(BaseDataSource):
    """
    DuckDB データソース実装。
    従来の DBConnector と同等の機能を提供。
    """

    def __init__(self, db_path: str, raw_db_path: Optional[str] = None):
        if not os.path.exists(db_path):
            raise FileNotFoundError(f"DuckDB not found: {db_path}")
        self.db_path = db_path
        self.raw_db_path = raw_db_path

    def execute_sql(self, sql: str) -> pd.DataFrame:
        """SQL を実行して DataFrame を返す"""
        with self.get_connection() as con:
            return con.execute(sql).df()

    @contextmanager
    def get_connection(self) -> Generator[Any, None, None]:
        """DuckDB コネクションを Read-Only で提供（書き込み不可）"""
        con = duckdb.connect(self.db_path, read_only=True)
        try:
            if self.raw_db_path and os.path.exists(self.raw_db_path):
                # 外部 DB (raw_db) をアタッチして View を参照可能にする
                con.execute(f"ATTACH '{self.raw_db_path}' AS raw_db (READ_ONLY)")
                con.execute("SET search_path = 'main,raw_db.main'")
            
            # OOM 回避策: ディスク退避（Spill to disk）を有効化
            db_dir = os.path.dirname(self.db_path)
            tmp_dir = os.path.join(db_dir, "tmp")
            os.makedirs(tmp_dir, exist_ok=True)
            con.execute(f"SET temp_directory = '{tmp_dir}'")
            
            # スレッド数を1に制限してメモリ消費を抑える
            con.execute("SET threads = 1")
            con.execute("SET preserve_insertion_order = false")
            
            yield con
        finally:
            con.close()
