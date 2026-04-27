import pandas as pd
import duckdb
import tushare as ts
from datetime import datetime
from pathlib import Path
import json
import logging
import os

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

_HERE = Path(__file__).resolve()
PROJECT_ROOT = _HERE.parent.parent.parent
DB_PATH = PROJECT_ROOT.parent / "shared_data" / "raw.duckdb"
KEY_PATH = PROJECT_ROOT.parent / "shared_config" / "key" / "tushare_api_key.json"
REPAIR_LIST_PATH = PROJECT_ROOT.parent / "shared_data" / "repair_list.json"

def get_trade_cal(pro, start_date, end_date):
    """Retrieve trading calendar from Tushare."""
    df = pro.trade_cal(exchange='SSE', is_open='1', 
                       start_date=start_date, end_date=end_date)
    return df['cal_date'].tolist()

def run():
    logging.info(">>> Starting Data Integrity Audit <<<")
    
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

    repair_tasks = []

    # Check 1: Missing Daily Data (Example: Last 30 trading days)
    end_date_str = datetime.now().strftime("%Y%m%d")
    start_date_str = (datetime.now() - pd.Timedelta(days=60)).strftime("%Y%m%d")
    
    trade_dates = get_trade_cal(pro, start_date_str, end_date_str)
    
    if not trade_dates:
        logging.warning("No trade dates found in recent period.")
    else:
        recent_date = trade_dates[-1]
        logging.info(f"Checking for missing daily data on {recent_date}...")
        
        with duckdb.connect(str(DB_PATH), read_only=True) as con:
            # Check how many stocks exist for the most recent trade date
            daily_count = con.execute(f"SELECT COUNT(*) FROM daily WHERE trade_date = '{recent_date}'").fetchone()[0]
            basic_count = con.execute(f"SELECT COUNT(*) FROM stock_basic WHERE list_status='L'").fetchone()[0]
            
            logging.info(f"Daily count on {recent_date}: {daily_count} / Expected: ~{basic_count}")
            
            if daily_count < (basic_count * 0.9): 
                # Less than 90% coverage
                logging.warning(f"Large gap detected for {recent_date} in 'daily' table.")
                repair_tasks.append({
                    "table": "daily",
                    "date": recent_date,
                    "reason": f"Expected ~{basic_count} but found {daily_count}"
                })

            # Check 2: Missing fina_indicator for key stocks (Last 2 years)
            logging.info(f"Checking fina_indicator coverage for 000001.SZ...")
            fina_dates = con.execute("SELECT DISTINCT end_date FROM fina_indicator WHERE ts_code='000001.SZ' ORDER BY end_date DESC LIMIT 4").fetchall()
            if len(fina_dates) < 4:
                logging.warning(f"Missing latest fina_indicators for 000001.SZ")
                repair_tasks.append({
                    "table": "fina_indicator",
                    "ts_code": "000001.SZ",
                    "reason": "Missing recent quarters"
                })

    if repair_tasks:
        logging.warning(f"Found {len(repair_tasks)} missing data issues. Generating repair list.")
        with open(REPAIR_LIST_PATH, 'w', encoding='utf-8') as f:
            json.dump(repair_tasks, f, indent=4, ensure_ascii=False)
        logging.info(f"Repair targets saved to {REPAIR_LIST_PATH}")
    else:
        logging.info("✅ No major data gaps detected.")

    logging.info(">>> Data Integrity Audit Completed <<<")


if __name__ == "__main__":
    run()
