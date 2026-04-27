import sys
import json
import logging
import time
import argparse
import threading
from pathlib import Path
from datetime import datetime, timedelta
from collections import deque
import pandas as pd
import concurrent.futures

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.append(str(PROJECT_ROOT))

try:
    from src.core.lib.tushare_api import TushareClient
except ImportError as e:
    print(f"Error: Could not import required module. Check python path. {e}")
    sys.exit(1)

import warnings
warnings.filterwarnings('ignore')

# Setup Logging
class NoWarningFilter(logging.Filter):
    def filter(self, record):
        return record.levelno != logging.WARNING

logger = logging.getLogger()
logger.setLevel(logging.INFO)
handler = logging.StreamHandler()
handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
handler.addFilter(NoWarningFilter())
if not logger.handlers:
    logger.addHandler(handler)
else:
    logger.handlers[0] = handler

# Define directories
DATA_DIR = PROJECT_ROOT.parent / "shared_data"
RAW_DIR = DATA_DIR / "raw"





# =============================================================================
# Rate Limiter
# =============================================================================
class RateLimiter:
    """Thread-safe rate limiter using sliding window.
    
    Ensures no more than `max_calls` API calls within `period` seconds.
    All threads share a single instance to accurately track global call count.
    """
    def __init__(self, max_calls=180, period=60):
        self.max_calls = max_calls
        self.period = period
        self.calls = deque()  # timestamps of recent calls
        self.lock = threading.Lock()
        self.total_calls = 0
        self.total_waits = 0

    def acquire(self):
        """Block until a call slot is available."""
        while True:
            with self.lock:
                now = time.time()
                # Remove timestamps older than the window
                while self.calls and self.calls[0] <= now - self.period:
                    self.calls.popleft()
                
                if len(self.calls) < self.max_calls:
                    self.calls.append(now)
                    self.total_calls += 1
                    return  # Slot acquired
                
                # Calculate wait time until oldest call expires
                wait_time = self.calls[0] + self.period - now + 0.1
                current_count = len(self.calls)
                self.total_waits += 1
            
            # Wait outside the lock
            logging.debug(
                f"[RateLimiter] Throttling: {current_count}/{self.max_calls} calls in window. "
                f"Waiting {wait_time:.1f}s... (total calls: {self.total_calls}, total waits: {self.total_waits})"
            )
            time.sleep(wait_time)

    def get_stats(self):
        """Return current stats for logging."""
        with self.lock:
            now = time.time()
            while self.calls and self.calls[0] <= now - self.period:
                self.calls.popleft()
            return {
                "calls_in_window": len(self.calls),
                "total_calls": self.total_calls,
                "total_waits": self.total_waits
            }


# =============================================================================
# Base Class
# =============================================================================
class BatchBase:
    def __init__(self):
        self.client = TushareClient()
        # 5000pt plan = 500 calls/min; use 490 as safety margin
        self.rate_limiter = RateLimiter(max_calls=490, period=60)
        logging.info("BatchBase initialized (RateLimiter: 490 calls/min).")

    def _get_recent_periods(self, date_str, n=2):
        """Helper to get the n most recent quarter end dates (YYYYMMDD)."""
        year = int(date_str[:4])
        month = int(date_str[4:6])
        
        periods = []
        # Current or previous quarter ends
        q_ends = [f"{year}0331", f"{year}0630", f"{year}0930", f"{year}1231"]
        
        # Sort and filter those <= date_str
        valid_ends = [q for q in q_ends if q <= date_str]
        valid_ends.sort(reverse=True)
        
        periods.extend(valid_ends)
        
        # If not enough, go to previous year
        while len(periods) < n:
            year -= 1
            periods.extend([f"{year}1231", f"{year}0930", f"{year}0630", f"{year}0331"])
            
        return periods[:n]

    def fetch_and_save_holders_to_duckdb(self, date_str):
        """
        Fetch top10_holders and top10_floatholders for the 2 most recent
        quarter-end periods and upsert new records into DuckDB.

        Strategy:
          - API: top10_holders / top10_floatholders (per-stock with period param)
          - For each period, find stocks that have NO records yet in DuckDB.
          - Fetch those missing stocks concurrently (max_workers=10).
          - Upsert results directly to DuckDB.
        """
        logging.info(f"Starting: fetch_and_save_holders_to_duckdb (date: {date_str})")
        periods = self._get_recent_periods(date_str, n=2)
        logging.info(f"Target periods for holders data: {periods}")
        
        import duckdb
        db_path = str(DATA_DIR / "raw.duckdb")
        
        # Setup Tables
        with duckdb.connect(db_path) as con:
            con.execute("""
                CREATE TABLE IF NOT EXISTS top10_holders (
                    ts_code VARCHAR, ann_date VARCHAR, end_date VARCHAR, 
                    holder_name VARCHAR, hold_amount DOUBLE, hold_ratio DOUBLE, rn INTEGER,
                    PRIMARY KEY (ts_code, ann_date, holder_name)
                )
                CREATE TABLE IF NOT EXISTS top_inst (
                    trade_date VARCHAR,
                    ts_code VARCHAR,
                    exalter VARCHAR,
                    buy DOUBLE,
                    buy_rate DOUBLE,
                    sell DOUBLE,
                    sell_rate DOUBLE,
                    net_buy DOUBLE,
                    side INTEGER,
                    reason VARCHAR,
                    PRIMARY KEY (trade_date, ts_code, exalter, reason, side)
                );
            """)
            con.execute("""
                CREATE TABLE IF NOT EXISTS top10_floatholders (
                    ts_code VARCHAR, ann_date VARCHAR, end_date VARCHAR, 
                    holder_name VARCHAR, hold_amount DOUBLE, hold_ratio DOUBLE, rn INTEGER,
                    PRIMARY KEY (ts_code, ann_date, holder_name)
                )
            """)


        # Get all stocks
        stocks = self._load_stock_map()
        if not stocks: return
        
        for period in periods:
            logging.info(f"Processing Holders for period: {period}")
            
            # Find stocks already in DB for this period
            with duckdb.connect(db_path) as con:
                done_holders = set(r[0] for r in con.execute(f"SELECT DISTINCT ts_code FROM top10_holders WHERE end_date='{period}'").fetchall())
                done_floats = set(r[0] for r in con.execute(f"SELECT DISTINCT ts_code FROM top10_floatholders WHERE end_date='{period}'").fetchall())

                
            missing_holders = [s['ts_code'] for s in stocks if s['ts_code'] not in done_holders]
            missing_floats = [s['ts_code'] for s in stocks if s['ts_code'] not in done_floats]
            
            logging.info(f"  Period {period}: Missing records for {len(missing_holders)} top10, {len(missing_floats)} float.")

            # Unified fetcher for parallel exec
            def fetch_one_stock_holders(ts_code, api_name, table_name):
                try:
                    df = self._api_call(api_name, ts_code=ts_code, period=period)
                    if df is not None and not df.empty:
                        # Add row number to help ID top holders if needed
                        df['rn'] = range(1, len(df)+1)
                        # ann_date can be null in some raw data, but it's part of PK. Drop if null.
                        df = df.dropna(subset=['ann_date', 'holder_name'])
                        if not df.empty:
                            with duckdb.connect(db_path) as c:
                                c.register('t_df', df)
                                c.execute(f"INSERT OR REPLACE INTO {table_name} BY NAME SELECT * FROM t_df")
                                c.unregister('t_df')

                            return 1
                except Exception as e:
                    logging.debug(f"    Error {ts_code} {api_name}: {e}")
                return 0

            # 1. Top 10 Holders
            if missing_holders:
                logging.info(f"  Fetching {len(missing_holders)} top10_holders...")
                with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
                    futures = [executor.submit(fetch_one_stock_holders, ts, 'top10_holders', 'top10_holders') for ts in missing_holders]
                    count = sum(f.result() for f in concurrent.futures.as_completed(futures))
                logging.info(f"  Added {count} stocks data to top10_holders")

            # 2. Top 10 Float Holders
            if missing_floats:
                logging.info(f"  Fetching {len(missing_floats)} top10_floatholders...")
                with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
                    futures = [executor.submit(fetch_one_stock_holders, ts, 'top10_floatholders', 'top10_floatholders') for ts in missing_floats]
                    count = sum(f.result() for f in concurrent.futures.as_completed(futures))
                logging.info(f"  Added {count} stocks data to top10_floatholders")

    def _load_stock_map(self):
        """Load ts_code and symbol from raw.duckdb stock_basic table."""
        import duckdb
        db_path = str(DATA_DIR / "raw.duckdb")
        try:
            with duckdb.connect(db_path, read_only=True) as con:
                # Get the latest basic info. Since we upsert by (trade_date, ts_code, symbol),
                # we just need the distinct list of codes.
                df = con.execute("SELECT DISTINCT ts_code, symbol FROM stock_basic").fetchdf()
                if df.empty:
                    logging.warning("No stocks found in stock_basic table.")
                    return []
                return df.to_dict('records')
        except Exception as e:
            logging.error(f"Error loading stock map from DuckDB: {e}")
            return []


    def _api_call(self, api_name, retries=3, **kwargs):
        """API call with rate limiting and retry."""
        import pandas as pd
        for attempt in range(retries):
            try:
                self.rate_limiter.acquire()
                return self.client.get_pro_data(api_name, **kwargs)
            except Exception as e:
                error_msg = str(e)
                if "指定数据不存在" in error_msg or "请确认参数" in error_msg or "没有权限" in error_msg:
                    logging.debug(f"API returned no data or ignored error ({api_name}): {error_msg}")
                    return pd.DataFrame()
                    
                if attempt < retries - 1:
                    wait = 30 * (attempt + 1)  # 30s, 60s, 90s backoff
                    logging.warning(f"API error ({api_name}, attempt {attempt+1}/{retries}): {e}. Retrying in {wait}s...")
                    time.sleep(wait)
                else:
                    logging.error(f"API call failed after {retries} attempts ({api_name}): {e}")
                    raise
        return pd.DataFrame()

    def _get_latest_trade_date(self, target_date):
        """Get the specific date if it is a trading day, otherwise get the latest previous trading day."""
        try:
            start_check = (datetime.strptime(target_date, "%Y%m%d") - timedelta(days=30)).strftime("%Y%m%d")
            df_cal = self._api_call('trade_cal', start_date=start_check, end_date=target_date, is_open='1')
            if not df_cal.empty:
                return str(df_cal['cal_date'].max())
        except Exception as e:
            logging.error(f"Failed to fetch trade calendar for {target_date}: {e}")
        return target_date




    # -------------------------------------------------------------------------
    # CSV save (with UPSERT logic)
    # -------------------------------------------------------------------------
    def _save_csv(self, df, symbol, api_name, append=False):
        """Save DataFrame to CSV per symbol with deduplication."""
        # Save to rawdata/{symbol}
        target_dir = RAW_DIR / symbol
        target_dir.mkdir(parents=True, exist_ok=True)
        file_path = target_dir / f"{api_name}.csv"
        
        try:
            # Determine deduplication key
            key_cols = self._get_dedup_keys(df, api_name)

            if file_path.exists() and append:
                try:
                    existing_df = pd.read_csv(file_path, dtype=str)
                    combined_df = pd.concat([existing_df, df.astype(str)], ignore_index=True)
                    
                    if key_cols:
                        combined_df = combined_df.drop_duplicates(subset=key_cols, keep='last')
                    else:
                        combined_df = combined_df.drop_duplicates(keep='last')
                    
                    sort_col = self._get_sort_col(combined_df, key_cols)
                    if sort_col:
                        combined_df = combined_df.sort_values(by=sort_col, ascending=False)

                    combined_df.to_csv(file_path, index=False, encoding='utf-8-sig')
                    return
                except Exception as e:
                    logging.warning(f"Could not merge {file_path}: {e}. Overwriting.")
            
            # Write new / Overwrite
            if not df.empty:
                if key_cols:
                    df = df.drop_duplicates(subset=key_cols, keep='last')
                    df = df.sort_values(by=key_cols[0], ascending=False)
                df.to_csv(file_path, index=False, encoding='utf-8-sig')
        except Exception as e:
            logging.error(f"Failed to save CSV {file_path}: {e}")

    def _get_dedup_keys(self, df, api_name):
        """Determine deduplication key columns based on API type."""
        if api_name == 'fina_indicator':
            # Use end_date + update_flag as composite key:
            #   same end_date + same update_flag → duplicate, skip
            #   same end_date + different update_flag → new info, keep
            keys = []
            if 'end_date' in df.columns:
                keys.append('end_date')
            if 'update_flag' in df.columns:
                keys.append('update_flag')
            return keys if keys else []
        

        if 'trade_date' in df.columns:
            return ['trade_date']
        elif 'end_date' in df.columns:
            if api_name in ['forecast', 'express']:
                keys = ['end_date']
                if 'ann_date' in df.columns:
                    keys.append('ann_date')
                if 'update_flag' in df.columns:
                    keys.append('update_flag')
                return keys
            return ['end_date']
        elif 'ann_date' in df.columns:
            if api_name == 'income':
                keys = ['end_date', 'report_type', 'update_flag']
                keys_in_df = [k for k in keys if k in df.columns]
                return keys_in_df if keys_in_df else ['ann_date']
            return ['ann_date']
        elif 'trade_date' in df.columns:
             # Fallback for daily_basic if handled here (though it usually goes through daily flow)
             return ['trade_date']
        return []

    def _get_sort_col(self, df, key_cols):
        """Determine sort column."""
        if key_cols:
            return key_cols[0]
        for col in ['trade_date', 'ann_date', 'end_date']:
            if col in df.columns:
                return col
        return None

    # -------------------------------------------------------------------------
    # Daily data processing (shared by Archive and DailyUpdate)
    # -------------------------------------------------------------------------
    def _process_single_date(self, date, ts_code_to_symbol):
        """Fetch and save daily data (daily + daily_basic + adj_factor) for one date."""
        logging.info(f"Processing daily data for {date}...")
            
        df_daily = self._api_call('daily', trade_date=date)
        if df_daily.empty:
            logging.info(f"No daily data for {date}.")
            return

        df_basic = self._api_call('daily_basic', trade_date=date)

        merged_df = df_daily
        if not df_basic.empty:
            if 'close' in df_basic.columns:
                df_basic_copy = df_basic.drop(columns=['close'])
            else:
                df_basic_copy = df_basic
            merged_df = pd.merge(df_daily, df_basic_copy, on=['ts_code', 'trade_date'], how='left', suffixes=('', '_basic'))
            
        df_adj = self._api_call('adj_factor', trade_date=date)
        if not df_adj.empty:
            merged_df = pd.merge(merged_df, df_adj, on=['ts_code', 'trade_date'], how='left', suffixes=('', '_adj'))
            
        merged_df = merged_df.astype(object).where(pd.notnull(merged_df), None)
        
        if merged_df.empty:
            return

        grouped = merged_df.groupby('ts_code')
        count = 0
        for ts_code, group in grouped:
            symbol = ts_code_to_symbol.get(ts_code)
            if not symbol:
                continue
            self._save_csv(group, symbol, "daily", append=True)
            count += 1


# =============================================================================
# Archive Job (Historical Data)
# =============================================================================
class ArchiveJob(BatchBase):
    """
    Archive Job: Fetch ALL historical data using date/period-based approach.

    Strategy (NOT per-stock):
      - daily / daily_basic / adj_factor      → by trade_date  (all stocks in 1 call)
      - fina_indicator_vip / income_vip /
        balancesheet_vip / cashflow_vip /
        forecast_vip / express_vip            → by period/quarter (all stocks in 1 call)

    Rate: 490 calls/min (5000pt plan = 500/min, -10 for safety margin).
    Parallelism: max_workers=10 for daily dates; sequential per quarter for financials.
    """

    # Financial APIs fetched by quarter period (not per-stock)
    # 各APIで必要なフィールドのみを指定してトークン消費を削減
    FINANCIAL_APIS = [
        ('fina_indicator_vip', 'fina_indicator', 
         'ts_code,ann_date,end_date,update_flag,roe,roa,netprofit_margin,grossprofit_margin,'
         'assets_turn,ar_turn,ca_turn,current_ratio,quick_ratio,debt_to_assets,eqt_to_debt,'
         'basic_eps_yoy,netprofit_yoy,op_yoy,ocf_yoy,bps,ocfps,fcff_ps,eps'),
        ('income_vip', 'income',
         'ts_code,ann_date,end_date,update_flag,report_type,total_revenue,revenue,operate_profit,'
         'total_profit,net_profit,eps_basic,eps_diluted'),
        ('balancesheet_vip', 'balancesheet',
         'ts_code,ann_date,end_date,update_flag,report_type,total_assets,total_liab,total_hldr_eqy_exc_min_int,'
         'total_hldr_eqy_inc_min_int,minority_int'),
        ('cashflow_vip', 'cashflow',
         'ts_code,ann_date,end_date,update_flag,report_type,net_cash_flows_oper_act,'
         'net_cash_flows_inv_act,net_cash_flows_fnc_act'),
        ('forecast_vip', 'forecast',
         'ts_code,ann_date,end_date,update_flag,type,p_change_min,p_change_max,net_profit_min,'
         'net_profit_max,summary,change_reason'),
        ('express_vip', 'express',
         'ts_code,ann_date,end_date,update_flag,operate_income,operate_profit,total_profit,'
         'net_profit,total_assets,total_hldr_eqy_exc_min_int,eps_basic'),
        ('fina_mainbz_vip', 'fina_mainbz',
         'ts_code,ann_date,end_date,update_flag,type,bz_item,bz_sales,bz_profit,bz_cost'),
    ]

    def run(self, start_date=None, end_date=None):
        """Run archive job for the specified date range.

        Args:
            start_date: Start date in YYYYMMDD format. Defaults to '19901219'.
            end_date:   End date in YYYYMMDD format. Defaults to today.
        """
        start = start_date or "19901219"
        end   = end_date   or datetime.now().strftime("%Y%m%d")
        logging.info(f">>> Starting Archive Job (date/period-based) {start} ~ {end} <<<")
        self.fetch_daily_data_archive(start, end)
        self.fetch_block_trade_archive(start, end)
        self.fetch_cyq_perf_archive(start, end)
        self.fetch_cyq_chips_archive(start, end)
        self.fetch_stk_ah_comparison_archive(start, end)
        self.fetch_moneyflow_archive(start, end)
        self.fetch_moneyflow_hsgt_archive(start, end)
        self.fetch_top_list_archive(start, end)
        self.fetch_top_inst_archive(start, end)
        self.fetch_financial_data_archive(start, end)
        logging.info(">>> Archive Job Completed <<<")

    # -------------------------------------------------------------------------
    # 1. daily / daily_basic / adj_factor  →  by trade_date
    # -------------------------------------------------------------------------
    def fetch_daily_data_archive(self, start_date=None, end_date=None):
        """Fetch daily + daily_basic + adj_factor for all history by trade_date.

        OPTIMIZED VERSION: Accumulates all rows into temp CSVs first, 
        then merges and saves per stock at the end.
        """
        str_start = start_date or "19901219"
        str_end   = end_date   or datetime.now().strftime("%Y%m%d")
        logging.info(f"Starting: Optimized fetch_daily_data_archive {str_start} ~ {str_end}")

        stocks = self._load_stock_map()
        if not stocks:
            logging.warning("No stocks loaded. Skipping.")
            return

        ts_code_to_symbol = {s['ts_code']: s['symbol'] for s in stocks}

        logging.info(f"Fetching trade calendar: {str_start} ~ {str_end}")

        try:
            df_cal = self._api_call('trade_cal', start_date=str_start, end_date=str_end, is_open='1')
            if df_cal.empty:
                logging.warning("No trading days found.")
                return

            trade_dates = sorted(df_cal['cal_date'].tolist())  # oldest first
            logging.info(f"Total trading days in range: {len(trade_dates)}")

            trade_dates = self._filter_unprocessed_dates(trade_dates, ts_code_to_symbol)
            logging.info(f"Dates to process: {len(trade_dates)}")
            
            if not trade_dates:
                logging.info("All dates already processed. Nothing to do.")
                return

            # --- Phase 1: Accumulate into 3 Heavy CSVs ---
            tmp_dir = DATA_DIR / "tmp"
            tmp_dir.mkdir(parents=True, exist_ok=True)
            
            path_daily = tmp_dir / "all_daily.csv"
            path_basic = tmp_dir / "all_basic.csv"
            path_adj   = tmp_dir / "all_adj.csv"

            # Clear existing tmp files for a fresh run
            for p in [path_daily, path_basic, path_adj]:
                if p.exists(): p.unlink()

            logging.info("Phase 1: Fetching and Accumulating to data/tmp/ (Heavy CSVs)...")
            
            write_lock = threading.Lock()
            start_ts = time.time()
            total    = len(trade_dates)
            done     = 0

            def process_date_and_append(date):
                try:
                    # Fetch 3 APIs
                    df_d = self._api_call('daily', trade_date=date)
                    df_b = self._api_call('daily_basic', trade_date=date)
                    df_a = self._api_call('adj_factor', trade_date=date)

                    with write_lock:
                        if not df_d.empty:
                            df_d.to_csv(path_daily, mode='a', header=not path_daily.exists(), index=False, encoding='utf-8-sig')
                        if not df_b.empty:
                            df_b.to_csv(path_basic, mode='a', header=not path_basic.exists(), index=False, encoding='utf-8-sig')
                        if not df_a.empty:
                            df_a.to_csv(path_adj,   mode='a', header=not path_adj.exists(),   index=False, encoding='utf-8-sig')
                    return True
                except Exception as e:
                    logging.error(f"Error on {date}: {e}")
                    return False

            with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
                futures = {executor.submit(process_date_and_append, d): d for d in trade_dates}
                for future in concurrent.futures.as_completed(futures):
                    done += 1
                    if done % 50 == 0 or done == total:
                        elapsed = time.time() - start_ts
                        rate    = done / elapsed * 60  # dates/min
                        eta_sec = (total - done) / (done / elapsed) if done else 0
                        logging.info(
                            f" Accumulating: {done}/{total} dates | "
                            f"{rate:.1f} dates/min | ETA {eta_sec/60:.1f} min"
                        )

            # Phase 2: Load Heavy CSVs and Explode to individual stock files
            logging.info("Phase 2: Loading Heavy CSVs and Exploding to individual stock files...")
            
            # Load daily data
            if path_daily.exists():
                logging.info("Loading all_daily.csv...")
                try:
                    df_all_daily = pd.read_csv(path_daily, dtype=str)
                    grouped_daily = df_all_daily.groupby('ts_code')
                    total_stocks_daily = len(grouped_daily)
                    s_done_daily = 0
                    
                    for ts_code, group in grouped_daily:
                        symbol = ts_code_to_symbol.get(ts_code)
                        if symbol:
                            self._save_csv(group, symbol, "daily", append=True)
                            s_done_daily += 1
                    logging.info(f"  Saved daily data for {s_done_daily}/{total_stocks_daily} stocks.")
                except Exception as e:
                    logging.error(f"  Error exploding daily data: {e}")
            
            # Load basic data
            if path_basic.exists():
                logging.info("Loading all_basic.csv...")
                try:
                    df_all_basic = pd.read_csv(path_basic, dtype=str)
                    grouped_basic = df_all_basic.groupby('ts_code')
                    total_stocks_basic = len(grouped_basic)
                    s_done_basic = 0
                    
                    for ts_code, group in grouped_basic:
                        symbol = ts_code_to_symbol.get(ts_code)
                        if symbol:
                            self._save_csv(group, symbol, "daily_basic", append=True)
                            s_done_basic += 1
                    logging.info(f"  Saved basic data for {s_done_basic}/{total_stocks_basic} stocks.")
                except Exception as e:
                    logging.error(f"  Error exploding basic data: {e}")
            
            # Load adj factor data
            if path_adj.exists():
                logging.info("Loading all_adj.csv...")
                try:
                    df_all_adj = pd.read_csv(path_adj, dtype=str)
                    grouped_adj = df_all_adj.groupby('ts_code')
                    total_stocks_adj = len(grouped_adj)
                    s_done_adj = 0
                    
                    for ts_code, group in grouped_adj:
                        symbol = ts_code_to_symbol.get(ts_code)
                        if symbol:
                            self._save_csv(group, symbol, "adj_factor", append=True)
                            s_done_adj += 1
                    logging.info(f"  Saved adj factor data for {s_done_adj}/{total_stocks_adj} stocks.")
                except Exception as e:
                    logging.error(f"  Error exploding adj factor data: {e}")
            
            # Clean up temporary files
            for p in [path_daily, path_basic, path_adj]:
                if p.exists():
                    p.unlink()
                    logging.info(f"  Removed temporary file: {p.name}")
            
            logging.info("Daily archive complete.")
        except Exception as e:
            logging.error(f"Error in fetch_daily_data_archive: {e}")

    def fetch_block_trade_archive(self, start_date=None, end_date=None):
        """Fetch historical block_trade for all dates."""
        str_start = start_date or "19901219"
        str_end   = end_date   or datetime.now().strftime("%Y%m%d")
        logging.info(f"Starting: fetch_block_trade_archive {str_start} ~ {str_end}")

        df_cal = self._api_call('trade_cal', start_date=str_start, end_date=str_end, is_open='1')
        if df_cal.empty:
            return
        trade_dates = sorted(df_cal['cal_date'].tolist())

        db_path = str(DATA_DIR / "raw.duckdb")
        import duckdb
        with duckdb.connect(db_path) as con:
            con.execute("""
                CREATE TABLE IF NOT EXISTS block_trade (
                    ts_code VARCHAR,
                    trade_date VARCHAR,
                    price DOUBLE,
                    vol DOUBLE,
                    amount DOUBLE,
                    buyer VARCHAR,
                    seller VARCHAR,
                    PRIMARY KEY (ts_code, trade_date, buyer, seller, price, vol)
                );
            """)
            for date in trade_dates:
                df = self._api_call('block_trade', trade_date=date)
                if df is not None and not df.empty:
                    con.register('temp_df', df)
                    con.execute("INSERT OR REPLACE INTO block_trade BY NAME SELECT * FROM temp_df")
                    logging.info(f"  block_trade {date}: Upserted {len(df)} records")
                    con.unregister('temp_df')
                else:
                    logging.debug(f"  block_trade {date}: No data")


    def fetch_cyq_perf_archive(self, start_date=None, end_date=None):
        """Fetch historical cyq_perf for all dates."""
        str_start = start_date or "19901219"
        str_end   = end_date   or datetime.now().strftime("%Y%m%d")
        logging.info(f"Starting: fetch_cyq_perf_archive {str_start} ~ {str_end}")

        df_cal = self._api_call('trade_cal', start_date=str_start, end_date=str_end, is_open='1')
        if df_cal.empty:
            return
        trade_dates = sorted(df_cal['cal_date'].tolist())

        db_path = str(DATA_DIR / "raw.duckdb")
        import duckdb
        with duckdb.connect(db_path) as con:
            con.execute("""
                CREATE TABLE IF NOT EXISTS cyq_perf (
                    ts_code VARCHAR,
                    trade_date VARCHAR,
                    his_low DOUBLE,
                    his_high DOUBLE,
                    cost_5pct DOUBLE,
                    cost_15pct DOUBLE,
                    cost_50pct DOUBLE,
                    cost_85pct DOUBLE,
                    cost_95pct DOUBLE,
                    weight_avg DOUBLE,
                    winner_rate DOUBLE,
                    PRIMARY KEY (ts_code, trade_date)
                );
            """)
            for date in trade_dates:
                df = self._api_call('cyq_perf', trade_date=date)
                if df is not None and not df.empty:
                    con.register('temp_df', df)
                    con.execute("INSERT OR REPLACE INTO cyq_perf BY NAME SELECT * FROM temp_df")
                    logging.info(f"  cyq_perf {date}: Upserted {len(df)} records")
                    con.unregister('temp_df')
                else:
                    logging.debug(f"  cyq_perf {date}: No data")


    def fetch_stk_ah_comparison_archive(self, start_date=None, end_date=None):
        """Fetch historical stk_ah_comparison."""
        logging.info(f"Starting: fetch_stk_ah_comparison_archive {start_date} ~ {end_date}")
        
        trade_dates = self._get_trade_dates(start_date, end_date)
        if not trade_dates:
            return

        db_path = str(DATA_DIR / "raw.duckdb")
        import duckdb
        with duckdb.connect(db_path) as con:
            con.execute("""
                CREATE TABLE IF NOT EXISTS stk_ah_comparison (
                    hk_code VARCHAR,
                    ts_code VARCHAR,
                    trade_date VARCHAR,
                    hk_name VARCHAR,
                    hk_pct_chg DOUBLE,
                    hk_close DOUBLE,
                    name VARCHAR,
                    close DOUBLE,
                    pct_chg DOUBLE,
                    ah_comparison DOUBLE,
                    ah_premium DOUBLE,
                    PRIMARY KEY (hk_code, ts_code, trade_date)
                );
            """)
            for date in trade_dates:
                df = self._api_call('stk_ah_comparison', trade_date=date)
                if df is not None and not df.empty:
                    con.register('temp_df', df)
                    con.execute("INSERT OR REPLACE INTO stk_ah_comparison BY NAME SELECT * FROM temp_df")
                    logging.info(f"  stk_ah_comparison {date}: Upserted {len(df)} records")
                    con.unregister('temp_df')
                else:
                    logging.debug(f"  stk_ah_comparison {date}: No data")


    def fetch_moneyflow_archive(self, start_date=None, end_date=None):
        """Fetch historical individual stock moneyflow."""
        logging.info(f"Starting: fetch_moneyflow_archive {start_date} ~ {end_date}")
        
        trade_dates = self._get_trade_dates(start_date, end_date)
        if not trade_dates:
            return

        db_path = str(DATA_DIR / "raw.duckdb")
        import duckdb
        with duckdb.connect(db_path) as con:
            con.execute("""
                CREATE TABLE IF NOT EXISTS moneyflow (
                    ts_code VARCHAR,
                    trade_date VARCHAR,
                    buy_sm_vol DOUBLE,
                    buy_sm_amount DOUBLE,
                    sell_sm_vol DOUBLE,
                    sell_sm_amount DOUBLE,
                    buy_md_vol DOUBLE,
                    buy_md_amount DOUBLE,
                    sell_md_vol DOUBLE,
                    sell_md_amount DOUBLE,
                    buy_lg_vol DOUBLE,
                    buy_lg_amount DOUBLE,
                    sell_lg_vol DOUBLE,
                    sell_lg_amount DOUBLE,
                    buy_elg_vol DOUBLE,
                    buy_elg_amount DOUBLE,
                    sell_elg_vol DOUBLE,
                    sell_elg_amount DOUBLE,
                    net_mf_vol DOUBLE,
                    net_mf_amount DOUBLE,
                    PRIMARY KEY (ts_code, trade_date)
                );
            """)
            for date in trade_dates:
                df = self._api_call('moneyflow', trade_date=date)
                if df is not None and not df.empty:
                    con.register('temp_df', df)
                    con.execute("INSERT OR REPLACE INTO moneyflow BY NAME SELECT * FROM temp_df")
                    logging.info(f"  moneyflow {date}: Upserted {len(df)} records")
                    con.unregister('temp_df')
                else:
                    logging.debug(f"  moneyflow {date}: No data")


    def fetch_moneyflow_hsgt_archive(self, start_date=None, end_date=None):
        """Fetch historical HSGT fund flow."""
        logging.info(f"Starting: fetch_moneyflow_hsgt_archive {start_date} ~ {end_date}")
        
        trade_dates = self._get_trade_dates(start_date, end_date)
        if not trade_dates:
            return

        db_path = str(DATA_DIR / "raw.duckdb")
        import duckdb
        with duckdb.connect(db_path) as con:
            con.execute("""
                CREATE TABLE IF NOT EXISTS moneyflow_hsgt (
                    trade_date VARCHAR,
                    ggt_ss DOUBLE,
                    ggt_sz DOUBLE,
                    hgt DOUBLE,
                    sgt DOUBLE,
                    north_money DOUBLE,
                    south_money DOUBLE,
                    PRIMARY KEY (trade_date)
                );
                CREATE TABLE IF NOT EXISTS top_list (
                    trade_date VARCHAR,
                    ts_code VARCHAR,
                    name VARCHAR,
                    close DOUBLE,
                    pct_change DOUBLE,
                    turnover_rate DOUBLE,
                    amount DOUBLE,
                    l_sell DOUBLE,
                    l_buy DOUBLE,
                    l_amount DOUBLE,
                    net_amount DOUBLE,
                    net_rate DOUBLE,
                    amount_rate DOUBLE,
                    float_values DOUBLE,
                    reason VARCHAR,
                    PRIMARY KEY (trade_date, ts_code, reason)
                );
                CREATE TABLE IF NOT EXISTS top_inst (
                    trade_date VARCHAR,
                    ts_code VARCHAR,
                    exalter VARCHAR,
                    buy DOUBLE,
                    buy_rate DOUBLE,
                    sell DOUBLE,
                    sell_rate DOUBLE,
                    net_buy DOUBLE,
                    side INTEGER,
                    reason VARCHAR,
                    PRIMARY KEY (trade_date, ts_code, exalter, reason, side)
                );
                CREATE TABLE IF NOT EXISTS top_inst (
                    trade_date VARCHAR,
                    ts_code VARCHAR,
                    exalter VARCHAR,
                    buy DOUBLE,
                    buy_rate DOUBLE,
                    sell DOUBLE,
                    sell_rate DOUBLE,
                    net_buy DOUBLE,
                    side INTEGER,
                    reason VARCHAR,
                    PRIMARY KEY (trade_date, ts_code, exalter, reason, side)
                );
            
            """)
            for date in trade_dates:
                df = self._api_call('moneyflow_hsgt', trade_date=date)
                if df is not None and not df.empty:
                    con.register('temp_df', df)
                    con.execute("INSERT OR REPLACE INTO moneyflow_hsgt BY NAME SELECT * FROM temp_df")
                    logging.info(f"  moneyflow_hsgt {date}: Upserted {len(df)} records")
                    con.unregister('temp_df')
                else:
                    logging.debug(f"  moneyflow_hsgt {date}: No data")


    def fetch_top_list_archive(self, start_date=None, end_date=None):
        """Fetch historical Dragon Tiger List (top_list)."""
        logging.info(f"Starting: fetch_top_list_archive {start_date} ~ {end_date}")
        
        trade_dates = self._get_trade_dates(start_date, end_date)
        if not trade_dates:
            return

        db_path = str(DATA_DIR / "raw.duckdb")
        import duckdb
        with duckdb.connect(db_path) as con:
            con.execute("""
                CREATE TABLE IF NOT EXISTS top_list (
                    trade_date VARCHAR,
                    ts_code VARCHAR,
                    name VARCHAR,
                    close DOUBLE,
                    pct_change DOUBLE,
                    turnover_rate DOUBLE,
                    amount DOUBLE,
                    l_sell DOUBLE,
                    l_buy DOUBLE,
                    l_amount DOUBLE,
                    net_amount DOUBLE,
                    net_rate DOUBLE,
                    amount_rate DOUBLE,
                    float_values DOUBLE,
                    reason VARCHAR,
                    PRIMARY KEY (trade_date, ts_code, reason)
                );
                CREATE TABLE IF NOT EXISTS top_inst (
                    trade_date VARCHAR,
                    ts_code VARCHAR,
                    exalter VARCHAR,
                    buy DOUBLE,
                    buy_rate DOUBLE,
                    sell DOUBLE,
                    sell_rate DOUBLE,
                    net_buy DOUBLE,
                    side INTEGER,
                    reason VARCHAR,
                    PRIMARY KEY (trade_date, ts_code, exalter, reason, side)
                );
            """)
            for date in trade_dates:
                df = self._api_call('top_list', trade_date=date)
                if df is not None and not df.empty:
                    con.register('temp_df', df)
                    con.execute("INSERT OR REPLACE INTO top_list BY NAME SELECT * FROM temp_df")
                    logging.info(f"  top_list {date}: Upserted {len(df)} records")
                    con.unregister('temp_df')
                else:
                    logging.debug(f"  top_list {date}: No data")


    def fetch_top_inst_archive(self, start_date=None, end_date=None):
        """Fetch historical Dragon Tiger Institution Detail (top_inst)."""
        logging.info(f"Starting: fetch_top_inst_archive {start_date} ~ {end_date}")
        
        trade_dates = self._get_trade_dates(start_date, end_date)
        if not trade_dates:
            return

        db_path = str(DATA_DIR / "raw.duckdb")
        import duckdb
        with duckdb.connect(db_path) as con:
            con.execute("""
                CREATE TABLE IF NOT EXISTS top_inst (
                    trade_date VARCHAR,
                    ts_code VARCHAR,
                    exalter VARCHAR,
                    buy DOUBLE,
                    buy_rate DOUBLE,
                    sell DOUBLE,
                    sell_rate DOUBLE,
                    net_buy DOUBLE,
                    side INTEGER,
                    reason VARCHAR,
                    PRIMARY KEY (trade_date, ts_code, exalter, reason, side)
                );
            """)
            for date in trade_dates:
                df = self._api_call('top_inst', trade_date=date)
                if df is not None and not df.empty:
                    con.register('temp_df', df)
                    con.execute("INSERT OR REPLACE INTO top_inst BY NAME SELECT * FROM temp_df")
                    logging.info(f"  top_inst {date}: Upserted {len(df)} records")
                    con.unregister('temp_df')
                else:
                    logging.debug(f"  top_inst {date}: No data")




    def fetch_cyq_chips_archive(self, start_date=None, end_date=None):
        """Fetch historical cyq_chips for all stocks.
        Note: requires ts_code, so we loop over stocks.
        """
        str_start = start_date or "19901219"
        str_end   = end_date   or datetime.now().strftime("%Y%m%d")
        logging.info(f"Starting: fetch_cyq_chips_archive {str_start} ~ {str_end}")

        stocks = self._load_stock_map()
        if not stocks:
            return

        db_path = str(DATA_DIR / "raw.duckdb")
        import duckdb
        with duckdb.connect(db_path) as con:
            con.execute("""
                CREATE TABLE IF NOT EXISTS cyq_chips (
                    ts_code VARCHAR,
                    trade_date VARCHAR,
                    price DOUBLE,
                    percent DOUBLE,
                    PRIMARY KEY (ts_code, trade_date, price)
                );
            """)


        def fetch_for_stock(ts_code):
            try:
                # Fetching without start/end for simplicity, 
                # but cyq_chips returns multiple recent dates.
                df = self._api_call('cyq_chips', ts_code=ts_code)
                if df is not None and not df.empty:
                    # Filter by date range if provided
                    if str_start and str_end:
                        df = df[(df['trade_date'] >= str_start) & (df['trade_date'] <= str_end)]
                    
                    if not df.empty:
                        with duckdb.connect(db_path) as c:
                            c.register('temp_df', df)
                            c.execute("INSERT OR REPLACE INTO cyq_chips BY NAME SELECT * FROM temp_df")
                            c.unregister('temp_df')

                        return len(df)
            except Exception as e:
                logging.debug(f"    Error cyq_chips {ts_code}: {e}")
            return 0

        logging.info(f"  Fetching cyq_chips for {len(stocks)} stocks...")
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(fetch_for_stock, s['ts_code']) for s in stocks]
            total_records = sum(f.result() for f in concurrent.futures.as_completed(futures))
        logging.info(f"  cyq_chips archive: Upserted {total_records} records total")

    # -------------------------------------------------------------------------
    # 2. Financial APIs  →  by quarter period
    # -------------------------------------------------------------------------
    def fetch_financial_data_archive(self, start_date=None, end_date=None):
        """Fetch all financial data for all history by quarter period.

        OPTIMIZED VERSION: Accumulates all rows into temp CSVs first,
        then reads each and saves per stock at the end.
        """
        str_start = start_date or "19900101"
        str_end   = end_date   or datetime.now().strftime("%Y%m%d")
        logging.info(f"Starting: Optimized fetch_financial_data_archive {str_start} ~ {str_end}")

        stocks = self._load_stock_map()
        if not stocks:
            return
        ts_code_to_symbol = {s['ts_code']: s['symbol'] for s in stocks}

        quarters = self._generate_quarters(str_start, str_end)
        total_q  = len(quarters)
        logging.info(f"Total quarters to process: {total_q} ({quarters[0]} ~ {quarters[-1]})")

        tmp_dir = DATA_DIR / "tmp"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        
        # Clear existing tmp files
        for _, save_name in self.FINANCIAL_APIS:
            p = tmp_dir / f"all_{save_name}.csv"
            if p.exists(): p.unlink()

        logging.info("Phase 1: Fetching and Accumulating to data/tmp/ (Heavy CSVs)...")
        for qi, q in enumerate(quarters, 1):
            logging.info(f"[{qi}/{total_q}] Quarter: {q}")
            for api_vip, save_name in self.FINANCIAL_APIS:
                tmp_path = tmp_dir / f"all_{save_name}.csv"
                self._fetch_financial_for_quarter(api_vip, tmp_path, q)

        # --- Phase 2 & 3: Load and Explode for Financial Data ---
        logging.info("Phase 2 & 3: Loading Heavy CSVs and Exploding to individual stock files...")
        for _, save_name in self.FINANCIAL_APIS:
            tmp_path = tmp_dir / f"all_{save_name}.csv"
            if not tmp_path.exists():
                continue
                
            logging.info(f" Loading and exploding {save_name}...")
            try:
                df_all = pd.read_csv(tmp_path, dtype=str)
                grouped = df_all.groupby('ts_code')
                total_stocks = len(grouped)
                s_done = 0
                
                for ts_code, group in grouped:
                    symbol = ts_code_to_symbol.get(ts_code)
                    if symbol:
                        self._save_csv(group, symbol, save_name, append=True)
                        s_done += 1
                logging.info(f"  Saved {save_name} for {s_done}/{total_stocks} stocks.")
            except Exception as e:
                logging.error(f"  Error exploding {save_name}: {e}")

        logging.info("Financial archive complete.")

    def _fetch_financial_for_quarter(self, api_vip, tmp_path, period):
        """Fetch one financial API for one quarter (all stocks) and append to tmp CSV."""
        offset = 0
        limit  = 6000
        page   = 0
        while True:
            try:
                df = self._api_call(api_vip, period=period, limit=limit, offset=offset)
                if df.empty:
                    if page == 0:
                        logging.debug(f"  {api_vip} period={period}: no data")
                    break

                # Write directly to the tmp CSV
                df.to_csv(tmp_path, mode='a', header=not tmp_path.exists(), index=False, encoding='utf-8-sig')

                page += 1
                logging.info(
                    f"  {api_vip} period={period} page={page} "
                    f"offset={offset}: {len(df)} rows accumulated"
                )

                if len(df) < limit:
                    break
                offset += len(df)

            except Exception as e:
                logging.error(f"  Error {api_vip} period={period} offset={offset}: {e}")
                break

    # -------------------------------------------------------------------------
    # Helpers
    # -------------------------------------------------------------------------
    def _generate_quarters(self, start_date=None, end_date=None):
        """Generate quarter-end date strings within [start_date, end_date].

        Args:
            start_date: YYYYMMDD string; quarters on/after this date are included.
            end_date:   YYYYMMDD string; quarters on/before this date are included.
        """
        start_int = int(start_date) if start_date else 19900101
        end_int   = int(end_date)   if end_date   else int(datetime.now().strftime("%Y%m%d"))
        start_year = int(str(start_int)[:4])
        end_year   = int(str(end_int)[:4])
        quarters   = []
        for year in range(start_year, end_year + 1):
            for q_end in ['0331', '0630', '0930', '1231']:
                period_str = f"{year}{q_end}"
                if start_int <= int(period_str) <= end_int:
                    quarters.append(period_str)
        return quarters

    def _filter_unprocessed_dates(self, trade_dates, ts_code_to_symbol):
        """Skip trade_dates already written to daily.csv (samples up to 20 stocks)."""
        sample_dates = set()
        checked = 0
        for symbol in list(ts_code_to_symbol.values()):
            daily_path = RAW_DIR / symbol / "daily.csv"
            if daily_path.exists():
                try:
                    df = pd.read_csv(daily_path, dtype=str, usecols=['trade_date'])
                    sample_dates.update(df['trade_date'].tolist())
                    checked += 1
                    if checked >= 20:
                        break
                except Exception:
                    continue

        if not sample_dates:
            logging.info("No existing daily.csv found. Processing all dates.")
            return trade_dates

        logging.info(f"Checked {checked} stocks. Found {len(sample_dates)} existing dates.")
        unprocessed = [d for d in trade_dates if d not in sample_dates]
        skipped     = len(trade_dates) - len(unprocessed)
        if skipped:
            logging.info(f"Skipping {skipped} already-processed dates.")
        return unprocessed


# =============================================================================
# Fina / Income Archive Job
# =============================================================================
class FinaIncomeArchiveJob(ArchiveJob):
    """
    Fina & Income Archive Job.

    Inherits from ArchiveJob and reuses its period-based financial fetch logic.
    Fetches: fina_indicator_vip, income_vip, balancesheet_vip,
             cashflow_vip, forecast_vip, express_vip
    — all stocks per quarter in a single API call (NOT per-stock).
    """
    def run(self, start_date=None, end_date=None):
        logging.info(">>> Starting Fina & Income Archive Job (period-based) <<<")
        self.fetch_financial_data_archive(start_date=start_date, end_date=end_date)
        logging.info(">>> Fina & Income Archive Job Completed <<<")

# =============================================================================
# Daily Update Job (Incremental)
# =============================================================================
class DailyUpdateJob(BatchBase):
    """
    Daily Update Job: Incremental daily data + financial disclosure updates.
    """
    def run(self, target_date=None):
        logging.info(f">>> Starting Daily Update Job (Target Date: {target_date or 'today'}) <<<")
        today = target_date or datetime.now().strftime("%Y%m%d")
        
        # ★ Fix 1: Fetch trade_cal ONCE and reuse — avoid double API call
        latest_trade_date = self._get_latest_trade_date(today)
        if latest_trade_date != today:
            logging.info(f"Today ({today}) is a market holiday. Skipping Daily Update Job.")
            return
        
        # 0. Fetch stock_basic and save to DuckDB
        self.fetch_and_save_stock_basic_to_duckdb(today)
        
        # 1. Fetch Daily transaction data and save directly to DuckDB
        self.fetch_and_save_daily_to_duckdb(today)
        
        # 1.5. Market Index Data (For RS calculation and Market Direction)
        self.fetch_index_data(today)

        # 2. Fetch Financial Data and save directly to DuckDB
        self.fetch_and_save_fina_to_duckdb(today)

        # 3. Fetch Detailed Chips Distribution
        self.fetch_and_save_cyq_chips_to_duckdb(today)

        # NOTE: Stock Analysis / Survival Volume は daily から除外。
        #       個別コマンドで実行: python manage.py analysis stock / survival

        logging.info(">>> Daily Update Job Completed (API fetch only) <<<")



    def fetch_and_save_daily_to_duckdb(self, date_str):
        """Fetch today's daily data for all stocks and Upsert directly into DuckDB."""
        logging.info(f"Fetching daily data for {date_str} and saving directly to DuckDB...")
        import duckdb
        db_path = str(DATA_DIR / "raw.duckdb")
        try:
            with duckdb.connect(db_path) as con:
                apis = [
                    ('daily', 'daily'), 
                    ('daily_basic', 'basic'), 
                    ('adj_factor', 'adj'),
                    ('block_trade', 'block_trade'),
                    ('cyq_perf', 'cyq_perf'),
                    ('stk_ah_comparison', 'stk_ah_comparison'),
                    ('moneyflow', 'moneyflow'),
                    ('moneyflow_hsgt', 'moneyflow_hsgt'),
                    ('top_list', 'top_list'),
                    ('top_inst', 'top_inst')
                ]
                
                # Ensure block_trade and cyq_perf schemas (daily context)
                con.execute("""
                    CREATE TABLE IF NOT EXISTS block_trade (
                        ts_code VARCHAR,
                        trade_date VARCHAR,
                        price DOUBLE,
                        vol DOUBLE,
                        amount DOUBLE,
                        buyer VARCHAR,
                        seller VARCHAR,
                        PRIMARY KEY (ts_code, trade_date, buyer, seller, price, vol)
                    );
                    CREATE TABLE IF NOT EXISTS cyq_perf (
                        ts_code VARCHAR,
                        trade_date VARCHAR,
                        his_low DOUBLE,
                        his_high DOUBLE,
                        cost_5pct DOUBLE,
                        cost_15pct DOUBLE,
                        cost_50pct DOUBLE,
                        cost_85pct DOUBLE,
                        cost_95pct DOUBLE,
                        weight_avg DOUBLE,
                        winner_rate DOUBLE,
                        PRIMARY KEY (ts_code, trade_date)
                    );
                    CREATE TABLE IF NOT EXISTS stk_ah_comparison (
                        hk_code VARCHAR,
                        ts_code VARCHAR,
                        trade_date VARCHAR,
                        hk_name VARCHAR,
                        hk_pct_chg DOUBLE,
                        hk_close DOUBLE,
                        name VARCHAR,
                        close DOUBLE,
                        pct_chg DOUBLE,
                        ah_comparison DOUBLE,
                        ah_premium DOUBLE,
                        PRIMARY KEY (hk_code, ts_code, trade_date)
                    );
                    CREATE TABLE IF NOT EXISTS moneyflow (
                        ts_code VARCHAR,
                        trade_date VARCHAR,
                        buy_sm_vol DOUBLE,
                        buy_sm_amount DOUBLE,
                        sell_sm_vol DOUBLE,
                        sell_sm_amount DOUBLE,
                        buy_md_vol DOUBLE,
                        buy_md_amount DOUBLE,
                        sell_md_vol DOUBLE,
                        sell_md_amount DOUBLE,
                        buy_lg_vol DOUBLE,
                        buy_lg_amount DOUBLE,
                        sell_lg_vol DOUBLE,
                        sell_lg_amount DOUBLE,
                        buy_elg_vol DOUBLE,
                        buy_elg_amount DOUBLE,
                        sell_elg_vol DOUBLE,
                        sell_elg_amount DOUBLE,
                        net_mf_vol DOUBLE,
                        net_mf_amount DOUBLE,
                        PRIMARY KEY (ts_code, trade_date)
                    );
                    CREATE TABLE IF NOT EXISTS moneyflow_hsgt (
                        trade_date VARCHAR,
                        ggt_ss DOUBLE,
                        ggt_sz DOUBLE,
                        hgt DOUBLE,
                        sgt DOUBLE,
                        north_money DOUBLE,
                        south_money DOUBLE,
                        PRIMARY KEY (trade_date)
                    );
                    CREATE TABLE IF NOT EXISTS top_list (
                        trade_date VARCHAR,
                        ts_code VARCHAR,
                        name VARCHAR,
                        close DOUBLE,
                        pct_change DOUBLE,
                        turnover_rate DOUBLE,
                        amount DOUBLE,
                        l_sell DOUBLE,
                        l_buy DOUBLE,
                        l_amount DOUBLE,
                        net_amount DOUBLE,
                        net_rate DOUBLE,
                        amount_rate DOUBLE,
                        float_values DOUBLE,
                        reason VARCHAR,
                        PRIMARY KEY (trade_date, ts_code, reason)
                    );
                    CREATE TABLE IF NOT EXISTS top_inst (
                        trade_date VARCHAR,
                        ts_code VARCHAR,
                        exalter VARCHAR,
                        buy DOUBLE,
                        buy_rate DOUBLE,
                        sell DOUBLE,
                        sell_rate DOUBLE,
                        net_buy DOUBLE,
                        side INTEGER,
                        reason VARCHAR,
                        PRIMARY KEY (trade_date, ts_code, exalter, reason, side)
                    );
                """)
    
                for api_name, table_name in apis:
                    df = self._api_call(api_name, trade_date=date_str)
                    if df is not None and not df.empty:
                        df_count = len(df)
                        try:
                            con.register('temp_df', df)
                            con.execute(f"INSERT OR REPLACE INTO {table_name} BY NAME SELECT * FROM temp_df")
                            logging.info(f"  -> Upserted {df_count} records into DuckDB table '{table_name}'")
                            con.unregister('temp_df')
                        except Exception as db_e:
                            logging.error(f"  -> DuckDB upsert failed for {table_name}: {db_e}")
                    else:
                        logging.info(f"  -> No data for {api_name} on {date_str}")
        except Exception as e:
            logging.error(f"Error fetching/saving daily data to DuckDB: {e}")

    def fetch_and_save_stock_basic_to_duckdb(self, date_str):
        """Fetch stock_basic data (all stocks) and Upsert directly into DuckDB."""
        logging.info(f"Fetching stock_basic data for {date_str} and saving directly to DuckDB...")
        import duckdb
        db_path = str(DATA_DIR / "raw.duckdb")
        try:
            with duckdb.connect(db_path) as con:
                fields = "ts_code,symbol,name,area,industry,fullname,enname,cnspell,market,exchange,curr_type,list_status,list_date,delist_date,is_hs,act_name,act_ent_type"
                df_l = self._api_call('stock_basic', list_status='L', fields=fields)
                df_d = self._api_call('stock_basic', list_status='D', fields=fields)
                df_p = self._api_call('stock_basic', list_status='P', fields=fields)
                df_bj = self._api_call('stock_basic', exchange='BJ', fields=fields)
                
                dfs = [df for df in [df_l, df_d, df_p, df_bj] if df is not None and not df.empty]

                if not dfs:
                    logging.warning("No stock_basic data fetched.")
                    return
                    
                df = pd.concat(dfs, ignore_index=True)
                df['trade_date'] = date_str
                df_count = len(df)
                
                # Since primary key is required, dynamically construct CREATE TABLE if it doesn't exist
                cols = [f"{c} VARCHAR" for c in df.columns if c not in ['trade_date', 'ts_code', 'symbol']]
                cols_def = ", ".join(cols)
                
                schema = f"""
                    CREATE TABLE IF NOT EXISTS stock_basic (
                        trade_date VARCHAR,
                        ts_code VARCHAR,
                        symbol VARCHAR,
                        {cols_def},
                        PRIMARY KEY (trade_date, ts_code, symbol)
                    )
                """
                con.execute(schema)
                
                con.register('temp_df', df)
                con.execute("INSERT OR REPLACE INTO stock_basic BY NAME SELECT * FROM temp_df")
                logging.info(f"  -> Upserted {df_count} records into DuckDB table 'stock_basic'")
                con.unregister('temp_df')
        except Exception as e:
            logging.error(f"Error fetching/saving stock_basic to DuckDB: {e}")

    def fetch_and_save_namechange_to_duckdb(self):
        """Fetch all namechange records and save into DuckDB for metadata fallback."""
        logging.info("Fetching namechange records and saving to DuckDB...")
        import duckdb
        db_path = str(DATA_DIR / "raw.duckdb")
        try:
            df = self._api_call('namechange')
            if df is None or df.empty:
                logging.warning("No namechange data fetched.")
                return
            
            with duckdb.connect(db_path) as con:
                con.execute("CREATE TABLE IF NOT EXISTS namechange (ts_code VARCHAR, name VARCHAR, start_date VARCHAR, end_date VARCHAR, ann_date VARCHAR, change_reason VARCHAR)")
                # Overwrite for fallback purposes
                con.register('tmp_nc', df)
                con.execute("DELETE FROM namechange")
                con.execute("INSERT INTO namechange SELECT * FROM tmp_nc")
                con.unregister('tmp_nc')
                logging.info(f"Successfully saved {len(df)} rows into namechange table.")
        except Exception as e:
            logging.error(f"Error fetching/saving namechange to DuckDB: {e}")


    def fetch_daily_data(self, date_str, skip_cal_check=False):
        """Fetch daily transaction data for a specific date.
        
        Args:
            date_str: Date in YYYYMMDD format.
            skip_cal_check: If True, skip the trade_cal API call (already confirmed by caller).
                            ★ Fix 1: Avoids redundant trade_cal call when run() already validated the date.
        """
        logging.info(f"Starting task: fetch_daily_data ({date_str})")

        stocks = self._load_stock_map()
        if not stocks:
            logging.warning("No stock map found.")
            return
        ts_code_to_symbol = {s['ts_code']: s['symbol'] for s in stocks}

        try:
            if not skip_cal_check:
                # ★ Fix 1: Only call trade_cal if not already verified by run()
                df_cal = self._api_call('trade_cal', start_date=date_str, end_date=date_str, is_open='1')
                if df_cal.empty:
                    logging.info(f"Market closed on {date_str}. Skipping.")
                    return
            
            logging.info(f"Market open ({date_str}). Fetching daily data...")
            self._process_single_date(date_str, ts_code_to_symbol)
        except Exception as e:
            logging.error(f"Error fetching daily data: {e}")

    # -------------------------------------------------------------------------
    # 1.5 Market Index Data Fetching
    # -------------------------------------------------------------------------
    def fetch_index_data(self, date_str):
        """Fetch daily data for major market indices.
        
        Targets:
            000001.SH (Shanghai Composite)
            399001.SZ (Shenzhen Component)
            399006.SZ (ChiNext)
            000300.SH (CSI 300)
        
        Logic: Incremental update. Fetch range: [last_saved_date + 1, today].
        """
        logging.info(f"Starting task: fetch_index_data ({date_str})")
        
        # Major Indices
        indices = [
            '000001.SH', # Shanghai Composite
            '399001.SZ', # Shenzhen Component
            '399006.SZ', # ChiNext (Growth)
            '000300.SH'  # CSI 300
        ]
        
        for ts_code in indices:
            self._update_single_index(ts_code, date_str)

    def _update_single_index(self, ts_code, end_date_str):
        import duckdb
        db_path = str(DATA_DIR / "raw.duckdb")
        with duckdb.connect(db_path) as con:
            start_date_str = "20200101" # Default
            try:
                res = con.execute(f"SELECT MAX(trade_date) FROM index_daily WHERE ts_code='{ts_code}'").fetchone()
                if res and res[0]:
                    last_date = str(res[0])
                    dt_last = datetime.strptime(last_date, "%Y%m%d")
                    start_date_str = (dt_last + timedelta(days=1)).strftime("%Y%m%d")
            except duckdb.CatalogException:
                pass # Table might not exist yet
            except Exception as e:
                logging.warning(f"Error checking index_daily for {ts_code}: {e}")
            
            if start_date_str > end_date_str:
                logging.debug(f"Index {ts_code} is up to date.")
                return

            logging.info(f"Fetching index {ts_code}: {start_date_str} ~ {end_date_str}")
            
            try:
                # Tushare API: index_daily
                df = self._api_call('index_daily', ts_code=ts_code, start_date=start_date_str, end_date=end_date_str)
                if not df.empty:
                    # Ensure table exists
                    con.execute("""
                        CREATE TABLE IF NOT EXISTS index_daily (
                            ts_code VARCHAR,
                            trade_date VARCHAR,
                            close DOUBLE,
                            open DOUBLE,
                            high DOUBLE,
                            low DOUBLE,
                            pre_close DOUBLE,
                            change DOUBLE,
                            pct_chg DOUBLE,
                            vol DOUBLE,
                            amount DOUBLE,
                            PRIMARY KEY (ts_code, trade_date)
                        )
                    """)
                    con.execute("INSERT OR REPLACE INTO index_daily SELECT * FROM df")
                    logging.info(f"  -> Upserted {len(df)} records into DuckDB table 'index_daily' for {ts_code}")
                else:
                    logging.info(f"No new data for index {ts_code}")
                    
            except Exception as e:
                logging.error(f"Failed to fetch index {ts_code}: {e}")


    def fetch_and_save_holders_to_duckdb(self, date_str):
        """
        Fetch top10_holders and top10_floatholders for the 2 most recent
        quarter-end periods and upsert new records into DuckDB.

        Strategy:
          - API: top10_holders / top10_floatholders (per-stock with period param)
          - For each period, find stocks that have NO records yet in DuckDB.
          - Fetch those missing stocks concurrently (max_workers=10).
          - Upsert results directly to DuckDB.
        """
        logging.info(f"Starting: fetch_and_save_holders_to_duckdb (date: {date_str})")
        periods = self._get_recent_periods(date_str, n=2)
        logging.info(f"Target periods for holders data: {periods}")

        import duckdb
        db_path = str(DATA_DIR / "raw.duckdb")

        holder_schema = """
            CREATE TABLE IF NOT EXISTS {table} (
                ts_code          VARCHAR,
                ann_date         VARCHAR,
                end_date         VARCHAR,
                holder_name      VARCHAR,
                hold_amount      DOUBLE,
                hold_ratio       DOUBLE,
                hold_float_ratio DOUBLE,
                hold_change      DOUBLE,
                holder_type      VARCHAR,
                PRIMARY KEY (ts_code, ann_date, end_date, holder_name)
            )
        """

        with duckdb.connect(db_path) as con:
            con.execute(holder_schema.format(table='top10_holders'))
            con.execute(holder_schema.format(table='top10_floatholders'))


        # Load ts_code list from raw.duckdb / stock_basic
        import duckdb as _ddb
        try:
            with _ddb.connect(db_path, read_only=True) as _con:
                _df = _con.execute("SELECT DISTINCT ts_code FROM stock_basic").fetchdf()
                all_ts_codes = _df['ts_code'].tolist() if not _df.empty else []
        except Exception as _e:
            logging.error(f"Failed to load ts_codes from stock_basic: {_e}")
            all_ts_codes = []


        apis = [
            ('top10_holders',      'top10_holders'),
            ('top10_floatholders', 'top10_floatholders'),
        ]
        write_lock = threading.Lock()

        for period in periods:
            for api_name, table_name in apis:
                # Find which ts_codes already have data for this period in DuckDB
                with duckdb.connect(db_path) as con:
                    existing = con.execute(
                        f"SELECT DISTINCT ts_code FROM {table_name} WHERE end_date='{period}'"
                    ).fetchdf()


                existing_codes = set(existing['ts_code'].tolist()) if not existing.empty else set()
                missing_codes = [c for c in all_ts_codes if c not in existing_codes]

                if not missing_codes:
                    logging.info(f"  [{table_name}] period={period}: All stocks already in DuckDB. Skipping.")
                    continue

                logging.info(f"  [{table_name}] period={period}: Fetching {len(missing_codes)} missing stocks...")
                total_new = 0
                results_buf = []

                def fetch_one(ts_code):
                    try:
                        self.rate_limiter.acquire() # ensure rate limit
                        # tushare has a strict 500/min limit for this endpoint and doesn't like burst traffic
                        time.sleep(0.12) # ~8 per second max
                        df = self.client.get_pro_data(api_name, ts_code=ts_code, period=period)
                        if df is not None and not df.empty:
                            for col in ['hold_amount', 'hold_ratio', 'hold_float_ratio', 'hold_change']:
                                if col in df.columns:
                                    df[col] = pd.to_numeric(df[col], errors='coerce')
                            return df
                    except Exception as e:
                        logging.debug(f"    {ts_code}: {e}")
                    return None

                # Fetch sequentially to avoid burst rate-limit errors from Tushare
                for i, c in enumerate(missing_codes):
                    if i % 500 == 0 and i > 0:
                        logging.info(f"    ...fetched {i}/{len(missing_codes)}")
                    result = fetch_one(c)
                    if result is not None and not result.empty:
                        results_buf.append(result)

                if results_buf:
                    df_all = pd.concat(results_buf, ignore_index=True)
                    with duckdb.connect(db_path) as con:
                        con.register('temp_holders', df_all)
                        con.execute(f"INSERT OR REPLACE INTO {table_name} BY NAME SELECT * FROM temp_holders")
                        con.unregister('temp_holders')
                        total_new = len(df_all)


                if total_new > 0:
                    logging.info(f"  [{table_name}] period={period}: Upserted {total_new} NEW records.")
                else:
                    logging.info(f"  [{table_name}] period={period}: No new records detected.")

        logging.info("fetch_and_save_holders_to_duckdb completed.")


    def _get_recent_periods(self, date_str, n=2):
        """Helper to get the most recent n quarter ends from date_str."""
        periods = []
        dt = datetime.strptime(date_str, "%Y%m%d")
        year = dt.year
        month = dt.month
        
        if month > 12: q = 4
        elif month >= 10: q = 3
        elif month >= 7: q = 2
        elif month >= 4: q = 1
        else: q = 0
        
        if q == 0:
            year -= 1
            q = 4
            
        q_ends = {1: '0331', 2: '0630', 3: '0930', 4: '1231'}
        for _ in range(n):
            periods.append(f"{year}{q_ends[q]}")
            q -= 1
            if q == 0:
                q = 4
                year -= 1
        return periods

    def fetch_and_save_fina_to_duckdb(self, date_str):
        """Fetch VIP financial data for the most recent 2 periods and Upsert directly into DuckDB."""
        logging.info(f"Starting: fetch_and_save_fina_to_duckdb (date: {date_str})")
        
        target_periods = self._get_recent_periods(date_str, n=2)
        logging.info(f"Target periods for financial data: {target_periods}")
        
        apis = [
            ('fina_indicator_vip', 'fina_indicator'),
            ('income_vip',         'income'),
            ('balancesheet_vip',   'balancesheet'),
            ('cashflow_vip',       'cashflow'),
            ('forecast_vip',       'forecast'),
            ('express_vip',        'express'),
            ('fina_mainbz_vip',    'fina_mainbz'),
        ]

        import duckdb
        db_path = str(DATA_DIR / "raw.duckdb")
        with duckdb.connect(db_path) as con:
            for p in target_periods:
                logging.info(f"Fetching VIP financial data for period {p}...")
                for api_vip, table_name in apis:
                    offset = 0
                    limit = 6000
                    while True:
                        try:
                            df = self._api_call(api_vip, period=p, limit=limit, offset=offset)
                            if df is None or df.empty:
                                logging.debug(f"  [{api_vip}] No data for period={p} offset={offset}")
                                break
                            
                            original_len = len(df)
                            
                            # Ensure update_flag exists for database schema consistency
                            if table_name == 'fina_mainbz' and 'update_flag' not in df.columns:
                                df['update_flag'] = '1'
                            
                            # Filter out rows with missing ann_date (PK constraint)
                            if 'ann_date' in df.columns:
                                df = df.dropna(subset=['ann_date'])
                                missing = original_len - len(df)
                                if missing > 0:
                                    logging.info(f"  [{api_vip}] Dropped {missing} rows with NULL ann_date (will fetch when announced)")
                            
                            if not df.empty:
                                try:
                                    con.register('temp_df', df)
                                    
                                    cols_df = list(df.columns)
                                    cols_db = [r[0] for r in con.execute(f"DESCRIBE {table_name}").fetchall()]
                                    shared_cols = [c for c in cols_df if c in cols_db]
                                    shared_cols_str = ", ".join([f'"{c}"' for c in shared_cols])
                                    
                                    # Very fast memory-based difference calculation
                                    diff_count = con.execute(f"SELECT count(*) FROM (SELECT {shared_cols_str} FROM temp_df EXCEPT SELECT {shared_cols_str} FROM {table_name})").fetchone()[0]
                                    
                                    if diff_count > 0:
                                        con.execute(f"INSERT OR REPLACE INTO {table_name} BY NAME SELECT * FROM temp_df")
                                        logging.info(f"  [{api_vip}] period={p} offset={offset}: Upserted {diff_count} NEW/MODIFIED records into '{table_name}'")
                                    else:
                                        logging.debug(f"  [{api_vip}] period={p} offset={offset}: No changes detected (0 diff rows)")
                                        
                                    con.unregister('temp_df')
                                except Exception as db_e:
                                    logging.error(f"  -> DuckDB upsert failed for {table_name}: {db_e}")
                                    break
                                    
                            if original_len < limit:
                                break
                            offset += original_len
                        except Exception as e:
                            logging.error(f"Error fetching {api_vip} for {p} (offset={offset}): {e}")
                            break

            logging.info("DuckDB transaction closed.")






    # -------------------------------------------------------------------------
    # 2-(1) Target Stock List Generation
    # -------------------------------------------------------------------------


    def fetch_and_save_cyq_chips_to_duckdb(self, date_str):
        """Fetch today's cyq_chips for all stocks and Upsert into DuckDB."""
        logging.info(f"Starting: fetch_and_save_cyq_chips_to_duckdb (date: {date_str})")
        
        stocks = self._load_stock_map()
        if not stocks: return

        db_path = str(DATA_DIR / "raw.duckdb")
        import duckdb
        with duckdb.connect(db_path) as con:
            con.execute("""
                CREATE TABLE IF NOT EXISTS cyq_chips (
                    ts_code VARCHAR,
                    trade_date VARCHAR,
                    price DOUBLE,
                    percent DOUBLE,
                    PRIMARY KEY (ts_code, trade_date, price)
                );
            """)


        def fetch_one(ts_code):
            try:
                df = self._api_call('cyq_chips', ts_code=ts_code, trade_date=date_str)
                if df is not None and not df.empty:
                    with duckdb.connect(db_path) as c:
                        c.register('temp_df', df)
                        c.execute("INSERT OR REPLACE INTO cyq_chips BY NAME SELECT * FROM temp_df")
                        c.unregister('temp_df')

                    return 1
            except Exception as e:
                logging.debug(f"    cyq_chips {ts_code}: {e}")
            return 0

        logging.info(f"  Fetching cyq_chips for {len(stocks)} stocks...")
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(fetch_one, s['ts_code']) for s in stocks]
            count = sum(f.result() for f in concurrent.futures.as_completed(futures))
        logging.info(f"  cyq_chips {date_str}: Added/Updated {count} stocks")

# =============================================================================
# Recover Job (Standalone)
# =============================================================================
class RecoverJob(BatchBase):
    """
    Reads data/repair_list.json generated by data_auditor and re-fetches missing data.
    """
    def run(self, target_date=None):
        logging.info(">>> Starting Recover Job <<<")
        repair_path = DATA_DIR / "repair_list.json"
        if not repair_path.exists():
            logging.info("✅ No repair_list.json found. System is healthy.")
            return

        with open(repair_path, "r", encoding="utf-8") as f:
            tasks = json.load(f)

        if not tasks:
            logging.info("✅ repair_list.json is empty. System is healthy.")
            return

        daily_job = DailyUpdateJob()

        for task in tasks:
            table = task.get("table")
            date_str = task.get("date")
            ts_code = task.get("ts_code")
            
            logging.info(f"-> Recovering task: {task}")
            
            if table == "daily" and date_str:
                daily_job.fetch_and_save_daily_to_duckdb(date_str)
            elif table == "fina_indicator" and ts_code:
                # the architecture doesn't have per-stock VIP fetch easily accessible here,
                # but we can trigger the archive fina or daily fina for all.
                # Currently, DailyUpdateJob.fetch_and_save_fina_to_duckdb just updates 2 recent quarters for all.
                # If a specific stock is missing, we could fetch via standard API, but we just trigger daily fina.
                daily_job.fetch_and_save_fina_to_duckdb(datetime.now().strftime("%Y%m%d"))
                
        logging.info(">>> Recover Job Completed <<<")
        # After successful completion, remove or clear the list to avoid reprocessing
        try:
             repair_path.unlink()
             logging.info("Removed repair_list.json.")
        except Exception as e:
             pass


# =============================================================================
# Holders Update Job (Standalone)
# =============================================================================
class DailyHoldersJob(BatchBase):
    """
    Separate job to update Top10 Holders data. Since this requires ~11,000 API calls 
    (1 per stock per period), it takes ~30-40 minutes and is separated from the main daily job.
    """
    def run(self, target_date=None):
        logging.info(f">>> Starting Holders Update Job (Target Date: {target_date or 'today'}) <<<")
        today = target_date or datetime.now().strftime("%Y%m%d")
        
        # Fetch Top10 Holders data and save directly to DuckDB (quarterly, incremental)
        self.fetch_and_save_holders_to_duckdb(today)
        
        logging.info(">>> Holders Update Job Completed <<<")

# =============================================================================
# Entry Point
# =============================================================================
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Tushare Batch Jobs")
    parser.add_argument(
        "mode", nargs="?", default="daily",
        choices=["daily", "archive", "archive_fina", "holders", "recover"],
        help="Job mode: daily (incremental), archive, archive_fina, holders, or recover"
    )
    parser.add_argument("--start", type=str, help="Start date (YYYYMMDD)")
    parser.add_argument("--end", type=str, help="End date (YYYYMMDD)")
    args = parser.parse_args()
    
    if args.mode == "archive":
        job = ArchiveJob()
        job.run(start_date=args.start, end_date=args.end)
    elif args.mode == "archive_fina":
        job = FinaIncomeArchiveJob()
        job.run(start_date=args.start, end_date=args.end)
    elif args.mode == "holders":
        job = DailyHoldersJob()
        if args.start:
            job.run(target_date=args.start)
        else:
            job.run()
    elif args.mode == "recover":
        job = RecoverJob()
        job.run()
    else:
        job = DailyUpdateJob()
        if args.start:
            # allow forcing a specific date for testing or backfill
            job.run(target_date=args.start)
        else:
            job.run()
