import pandas as pd
import duckdb
import tushare as ts
import time
from pathlib import Path
import json
import os
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

_HERE = Path(__file__).resolve()
PROJECT_ROOT = _HERE.parent.parent.parent
DB_PATH = PROJECT_ROOT.parent / "shared_data" / "raw.duckdb"
KEY_PATH = PROJECT_ROOT.parent / "shared_config" / "key" / "tushare_api_key.json"

API_MAP = {
    'daily': 'daily',
    'basic': 'daily_basic',
    'adj': 'adj_factor',
    'block_trade': 'block_trade',
    'cyq_perf': 'cyq_perf',
    'stk_ah_comparison': 'stk_ah_comparison',
    'moneyflow': 'moneyflow',
    'moneyflow_hsgt': 'moneyflow_hsgt',
    'top_list': 'top_list',
    'top_inst': 'top_inst',
    'fina_indicator': 'fina_indicator',
    'income': 'income',
    'balancesheet': 'balancesheet',
    'cashflow': 'cashflow',
    'forecast': 'forecast',
    'express': 'express',
    'fina_mainbz': 'fina_mainbz',
    'margin': 'margin',
    'margin_detail': 'margin_detail',
    'cyq_chips': 'cyq_chips',
    'index_daily': 'index_daily',
    'stock_basic': 'stock_basic',
    'top10_holders': 'top10_holders',
    'top10_floatholders': 'top10_floatholders'
}

def run():
    logging.info(">>> Starting Schema Audit (API vs DuckDB) <<<")
    
    if not KEY_PATH.exists():
        logging.error(f"API key file not found: {KEY_PATH}")
        return
        
    with open(KEY_PATH, 'r') as f:
        key_data = json.load(f)
    ts.set_token(key_data['api_key'])
    pro = ts.pro_api()

    if not DB_PATH.exists():
        logging.error(f"DB file not found: {DB_PATH}")
        return

    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        tables = [r[0] for r in con.execute("SHOW TABLES").fetchall()]
        
        has_warnings = False
        
        for table in tables:
            if table not in API_MAP:
                continue
                
            api_name = API_MAP[table]
            try:
                sample = con.execute(f"SELECT * FROM {table} LIMIT 1").fetchdf()
            except Exception as e:
                logging.warning(f"Failed to read table {table}: {e}")
                continue
                
            params = {}
            if sample.empty:
                logging.info(f"[{table}] DB is empty. Trying generic query...")
            else:
                if 'trade_date' in sample.columns and pd.notna(sample.iloc[0]['trade_date']):
                    params['trade_date'] = str(sample.iloc[0]['trade_date'])
                elif 'ann_date' in sample.columns and pd.notna(sample.iloc[0]['ann_date']):
                    params['ann_date'] = str(sample.iloc[0]['ann_date'])

                if 'ts_code' in sample.columns and pd.notna(sample.iloc[0]['ts_code']):
                    params['ts_code'] = str(sample.iloc[0]['ts_code'])
                    
            if table == 'fina_mainbz':
                params = {'ts_code': '000001.SZ', 'type': 'P'}
            elif table == 'stock_basic':
                params = {'list_status': 'L'}
            elif table == 'index_daily':
                params = {'ts_code': '000300.SH'}
            
            try:
                params = {k: v for k, v in params.items() if v}
                df = pro.query(api_name, **params)
                
                if df.empty and 'ts_code' in params:
                     fallback = {k: v for k, v in params.items() if k == 'ts_code'}
                     df = pro.query(api_name, **fallback)
                     
            except Exception as e:
                logging.error(f"Failed to query API '{api_name}': {e}")
                continue
                
            time.sleep(0.3)  # Rate limiting
            
            if df.empty:
                logging.warning(f"[{table}] Could not fetch data from API to compare schema.")
                continue
                
            api_cols = set(df.columns)
            db_cols = set(sample.columns) if not sample.empty else set()
            
            missing_in_db = api_cols - db_cols
            extra_in_db = db_cols - api_cols
            
            if not missing_in_db and not extra_in_db:
                 pass # PERFECT MATCH
            else:
                 logging.info(f"--- Table: {table} (API: {api_name}) ---")
                 if missing_in_db:
                     logging.error(f"❌ DBに不足している項目 (APIにはある): {', '.join(missing_in_db)}")
                     has_warnings = True
                 if extra_in_db:
                     logging.warning(f"⚠️ DB側にのみ存在する項目 (APIにはない): {', '.join(extra_in_db)}")
                     has_warnings = True
                     
    if not has_warnings:
        logging.info("✅ All tables are in sync with Tushare API.")
    logging.info(">>> Schema Audit Completed <<<")


if __name__ == "__main__":
    run()
