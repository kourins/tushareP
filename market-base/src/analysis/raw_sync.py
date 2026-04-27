"""
market-base / raw_sync.py
=========================
raw.duckdb から analysis.duckdb へ、Config(view_config.json)の設定に基づいて
データを物理テーブルとして自動同期・配布するスクリプト。
"""
import duckdb
import json
import logging
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

_HERE = Path(__file__).resolve()
PROJECT_ROOT = _HERE.parent.parent.parent
SHARED_DATA = PROJECT_ROOT.parent / "shared_data"
CONFIG_PATH = PROJECT_ROOT.parent / "shared_config" / "view" / "view_config.json"

RAW_DB = SHARED_DATA / "raw.duckdb"
ANALYSIS_DB = SHARED_DATA / "analysis.duckdb"

def load_config():
    if not CONFIG_PATH.exists():
        logging.warning(f"Config file not found at {CONFIG_PATH}. Using default empty config.")
        return {"raw_sync_config": {"default_strategy": {"type": "filter_days_ago", "days": 1000, "target_type": "table"}, "tables": {}}}
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)

def run_sync():
    config_root = load_config().get("raw_sync_config", {})
    default_strategy = config_root.get("default_strategy", {"type": "filter_days_ago", "days": 1000, "target_type": "table"})
    table_configs = config_root.get("tables", {})
    sql_strategy_configs = config_root.get("sql_strategy", {})

    with duckdb.connect(str(ANALYSIS_DB)) as con:
        # raw.duckdbをアタッチ
        con.execute(f"ATTACH '{RAW_DB}' AS raw_db (READ_ONLY)")
        
        # raw.duckdb の全テーブルを取得
        raw_tables = [r[0] for r in con.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'main' AND table_catalog = 'raw_db' AND table_type = 'BASE TABLE'").fetchall()]
        
        # 1. raw.duckdbに存在するテーブルの同期処理
        for table in raw_tables:
            # テーブル個別のConfigがあれば取得、なければデフォルトを適用
            t_conf = table_configs.get(table, default_strategy)
            sync_type = t_conf.get("type", "ignore")
            
            if sync_type == "ignore":
                logging.info(f"Skipping table '{table}' (ignore config)")
                continue
                
            columns = ", ".join(t_conf.get("columns")) if t_conf.get("columns") else "*"
            limit_clause = f" LIMIT {t_conf['limit']}" if "limit" in t_conf else ""
            
            target_name = t_conf.get("target_name", table)
            target_type = t_conf.get("target_type", "table").upper()
            
            sql = ""
            if sync_type == "full":
                sql = f"CREATE OR REPLACE {target_type} {target_name} AS SELECT {columns} FROM raw_db.main.{table}{limit_clause}"
            
            elif sync_type == "filter_days_ago":
                days = t_conf.get("days", 1000)
                # 日付カラムの自動判定 (trade_date, ann_date, start_date 等)
                columns_info = con.execute(f"DESCRIBE raw_db.main.{table}").fetchall()
                col_names = [c[0] for c in columns_info]
                
                date_col = None
                for candidate in ["trade_date", "ann_date", "start_date", "end_date", "list_date"]:
                    if candidate in col_names:
                        date_col = candidate
                        break
                        
                if not date_col:
                    logging.warning(f"No date column found for '{table}'. Falling back to full copy.")
                    sql = f"CREATE OR REPLACE {target_type} {target_name} AS SELECT {columns} FROM raw_db.main.{table}{limit_clause}"
                else:
                    # 型の判定 (BIGINT or VARCHAR)
                    col_type = next(c[1] for c in columns_info if c[0] == date_col)
                    date_expr = f"CAST(strftime(CURRENT_DATE - INTERVAL '{days} days', '%Y%m%d') AS BIGINT)"
                    if col_type == "VARCHAR":
                        date_expr = f"strftime(CURRENT_DATE - INTERVAL '{days} days', '%Y%m%d')"
                        
                    sql = f"CREATE OR REPLACE {target_type} {target_name} AS SELECT {columns} FROM raw_db.main.{table} WHERE {date_col} >= {date_expr}{limit_clause}"
                    
            elif sync_type == "custom_sql":
                where = t_conf.get("where", "1=1")
                sql = f"CREATE OR REPLACE {target_type} {target_name} AS SELECT {columns} FROM raw_db.main.{table} WHERE {where}{limit_clause}"
                
            elif sync_type == "raw_sql":
                sql_def = t_conf.get("sql", "")
                if sql_def:
                    sql = f"CREATE OR REPLACE {target_type} {target_name} AS {sql_def}"
            
            if sql:
                logging.info(f"Syncing source '{table}' -> {target_type} '{target_name}' (strategy: {sync_type})...")
                try:
                    # 型変更(Table <-> View)の衝突を防ぐため、現在の型を調べて正確なDROPを実行する
                    # DROP TABLE IF EXISTS が View に対して投げられるとエラーになるため
                    existing_info = con.execute(f"SELECT table_type FROM information_schema.tables WHERE table_schema = 'main' AND table_catalog = current_catalog() AND table_name = '{target_name}'").fetchone()
                    if existing_info:
                        existing_type = existing_info[0]
                        if existing_type == 'VIEW':
                            con.execute(f"DROP VIEW IF EXISTS {target_name}")
                        else:
                            con.execute(f"DROP TABLE IF EXISTS {target_name}")
                            
                    con.execute(sql)
                except Exception as e:
                    logging.error(f"Failed to sync '{table}': {e}")
                    
        # 2. sql_strategy ブロックで定義されている カスタムビュー/テーブルの作成
        for key_name, t_conf in sql_strategy_configs.items():
            sql_def = t_conf.get("sql", "")
            target_type = t_conf.get("target_type", "table").upper()
            target_name = t_conf.get("target_name", key_name)
            
            if sql_def:
                logging.info(f"Creating logical {target_type.lower()} '{target_name}' from sql_strategy...")
                try:
                    # 型変更の衝突を防ぐためDROP
                    existing_info = con.execute(f"SELECT table_type FROM information_schema.tables WHERE table_schema = 'main' AND table_catalog = current_catalog() AND table_name = '{target_name}'").fetchone()
                    if existing_info:
                        existing_type = existing_info[0]
                        if existing_type == 'VIEW':
                            con.execute(f"DROP VIEW IF EXISTS {target_name}")
                        else:
                            con.execute(f"DROP TABLE IF EXISTS {target_name}")
                            
                    # CREATE OR REPLACE {target_type} ... AS ... 形式にする
                    full_sql = f"CREATE OR REPLACE {target_type} {target_name} AS {sql_def}"
                    con.execute(full_sql)
                except Exception as e:
                    logging.error(f"Failed to create logical {target_type.lower()} '{target_name}': {e}")

if __name__ == "__main__":
    logging.info(">>> Starting Config-Driven Raw Data Synchronization <<<")
    run_sync()
    logging.info(">>> Synchronization Completed <<<")
