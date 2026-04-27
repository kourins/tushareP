import os
import json
import duckdb
from typing import Any, Dict
from src.utils.logger import logger


class StrategyViewManager:
    """
    config/strategyView.json に基づき、戦略固有の db/strategyDB.duckdb に
    テーブル/View を構築する。
    """

    DB_NAME = "db/strategyDB.duckdb"
    CONFIG_NAME = "config/strategyView.json"

    # ------------------------------------------------------------------
    # public
    # ------------------------------------------------------------------
    def init_strategy_db(self, strategy_dir: str, raw_db_path: str) -> Dict[str, Any]:
        """
        1. strategyView.json をロード
        2. db/strategyDB.duckdb を作成（既存なら上書き）
        3. tables セクション → ソースデータをコピー/フィルタ
        4. sql_strategy セクション → SQL を実行して View/Table 作成
        """
        strategy_dir = os.path.abspath(strategy_dir)
        db_path = os.path.join(strategy_dir, self.DB_NAME)
        config_path = os.path.join(strategy_dir, self.CONFIG_NAME)

        # config ロード
        if not os.path.exists(config_path):
            logger.warning(f"strategyView.json not found at {config_path}. Skipping.")
            return {"status": "skipped", "reason": "no config"}

        with open(config_path, "r", encoding="utf-8") as f:
            config = json.load(f)

        raw_cfg = config.get("raw_sync_config", config)
        tables_cfg = raw_cfg.get("tables", {})
        sql_cfg = raw_cfg.get("sql_strategy", {})

        # DB ディレクトリ確保
        db_dir = os.path.dirname(db_path)
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)

        # 既存DBがあれば削除（クリーンビルド）
        if os.path.exists(db_path):
            os.remove(db_path)
            logger.info(f"Removed existing {db_path} for clean build")

        logger.info(f"=== Building strategyDB: {db_path} ===")
        stats = {"tables_created": 0, "views_created": 0, "errors": 0}

        try:
            with duckdb.connect(db_path, read_only=False) as con:
                # 1. raw_db をアタッチ
                con.execute(f"ATTACH '{raw_db_path}' AS raw_db (READ_ONLY)")
                # raw_db 側のテーブルを直接参照可能にする
                con.execute("SET search_path = 'main,raw_db.main'")
                
                # OOM 防止のための設定（ディスクへの退避を許可）
                con.execute("PRAGMA memory_limit='4GB'")
                con.execute("SET preserve_insertion_order = false")
                # DB と同じディレクトリに一時ファイルを作成
                tmp_dir = os.path.join(db_dir, "tmp")
                os.makedirs(tmp_dir, exist_ok=True)
                con.execute(f"SET temp_directory = '{tmp_dir}'")
                
                logger.info(f"Attached raw_db: {raw_db_path} (search_path & performance settings set)")

                # 2. tables セクション処理
                for table_name, tbl_cfg in tables_cfg.items():
                    self._sync_table(con, table_name, tbl_cfg, stats)

                # 3. sql_strategy セクション処理
                for key, sql_cfg in sql_cfg.items():
                    self._exec_sql_strategy(con, key, sql_cfg, stats)

        except Exception as e:
            logger.error(f"Failed to build strategyDB: {e}")
            stats["errors"] += 1

        logger.info(f"=== Done. Stats: {stats} ===")
        return {"status": "done", "stats": stats, "db_path": db_path}

    # ------------------------------------------------------------------
    # internal: table sync
    # ------------------------------------------------------------------
    def _sync_table(self, con: duckdb.DuckDBPyConnection,
                    table_name: str, cfg: dict, stats: dict):
        """raw_db から strategyDB にテーブル/ビューを配置"""
        t_type = cfg.get("type", "ignore")
        target = cfg.get("target_type", "table")
        target_name = cfg.get("target_name", table_name)

        if t_type == "ignore":
            logger.debug(f"Skipping table (ignored): {table_name}")
            return

        # ソース SQL 構築
        if t_type == "raw_sql":
            sql = cfg.get("sql", f"SELECT * FROM raw_db.main.{table_name}")
        elif t_type == "filter_days_ago":
            days = cfg.get("days", 3650)
            sql = (f"SELECT * FROM raw_db.main.{table_name} "
                   f"WHERE trade_date >= CAST(strftime(CURRENT_DATE - INTERVAL '{days} days', '%Y%m%d') AS BIGINT)")
        else:
            # full
            sql = f"SELECT * FROM raw_db.main.{table_name}"

        try:
            if target == "table":
                con.execute(f"CREATE TABLE {target_name} AS {sql}")
                stats["tables_created"] += 1
                logger.info(f"  Table created: {target_name} (type={t_type})")
            elif target == "view":
                con.execute(f"CREATE OR REPLACE VIEW {target_name} AS {sql}")
                stats["views_created"] += 1
                logger.info(f"  View created: {target_name} (type={t_type})")
        except Exception as e:
            logger.error(f"  Failed to sync table/view {target_name}: {e}")
            stats["errors"] += 1

    # ------------------------------------------------------------------
    # internal: sql strategy
    # ------------------------------------------------------------------
    def _exec_sql_strategy(self, con: duckdb.DuckDBPyConnection,
                            key: str, cfg: dict, stats: dict):
        """定義済み SQL を実行して View/Table を作成"""
        target_type = cfg.get("target_type", "view")
        target_name = cfg.get("target_name", key)
        sql = cfg.get("sql", "")
        desc = cfg.get("description", "")

        if not sql:
            logger.warning(f"  sql_strategy '{key}' has no SQL. Skipping.")
            return

        # リスト形式なら結合
        if isinstance(sql, list):
            sql = "\n".join(sql)

        # 末尾のセミコロンを削除（ラッピング時や分割時のエラー防止）
        sql = sql.strip()
        if sql.endswith(";"):
            sql = sql[:-1].strip()

        logger.info(f"  Executing sql_strategy: {key} → {target_name} ({desc})")

        # 自動ラッピング機能: CREATE 文が含まれていない SELECT などの場合
        sql_upper = sql.upper()
        if target_type in ["view", "table"] and target_name:
            # すでに CREATE 文や WITH 文で始まっていない場合はラップする
            if not (sql_upper.startswith("CREATE") or sql_upper.startswith("WITH")):
                sql = f"CREATE OR REPLACE {target_type.upper()} {target_name} AS (\n{sql}\n)"
                logger.info(f"    (Auto-wrapped in CREATE {target_type.upper()})")

        # 複数ステートメント対応（; 区切り）
        # ただし、AS (...) 内の ; は分割してはいけないため。簡易的な分割のみ。
        # 通常は1つのメインステートメントを想定
        statements = [s.strip() for s in sql.split(";") if s.strip()]

        try:
            for stmt in statements:
                con.execute(stmt)

            if target_type == "table":
                stats["tables_created"] += 1
                logger.info(f"    ✓ Table created: {target_name}")
            elif target_type == "view":
                stats["views_created"] += 1
                logger.info(f"    ✓ View created: {target_name}")
        except Exception as e:
            logger.error(f"    ✗ Failed sql_strategy '{key}': {e}")
            logger.error(f"      Statement: {stmt[:200]}...")
            stats["errors"] += 1
