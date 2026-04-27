import sys
import os
import pandas as pd
import numpy as np
import duckdb
from pathlib import Path

# Add project root to path
project_root = Path(__file__).resolve().parent
sys.path.append(str(project_root / "yukizou/src"))

from core.backtester import Backtester, _score_daily

def analyze_trade_count():
    db_path = str(project_root / "shared_data/raw.duckdb")
    strategy_name = "anomaly_v1"
    target_date = 20231229 # Let's pick a specific date
    
    bt = Backtester(db_path, strategy_name)
    con = bt._get_connection()
    
    # 共通のベース抽出
    base_query = """
    SELECT 
        d.trade_date, d.ts_code, d.close, d.vol, (d.pct_chg / 100.0) as price_change_pct,
        AVG(d.vol) OVER w_vol AS vol_mean,
        STDDEV_POP(d.vol) OVER w_vol AS vol_std,
        STDDEV_POP(d.pct_chg / 100.0) OVER w_volatility AS volatility,
        COUNT(d.close) OVER w_ma AS history_days,
        ba.total_mv, d.amount
    FROM daily d
    LEFT JOIN basic ba ON d.ts_code = ba.ts_code AND d.trade_date = ba.trade_date
    WHERE d.trade_date <= {date} AND d.trade_date >= {date} - 10000
    WINDOW 
        w_ma AS (PARTITION BY d.ts_code ORDER BY d.trade_date ROWS BETWEEN 199 PRECEDING AND CURRENT ROW),
        w_vol AS (PARTITION BY d.ts_code ORDER BY d.trade_date ROWS BETWEEN 29 PRECEDING AND CURRENT ROW),
        w_volatility AS (PARTITION BY d.ts_code ORDER BY d.trade_date ROWS BETWEEN 9 PRECEDING AND CURRENT ROW)
    """.format(date=target_date)
    
    print(f"Analyzing date: {target_date}")
    full_data = con.execute(base_query).df()
    # 当日分のみ
    daily_raw = full_data[full_data['trade_date'] == target_date].copy()
    daily_raw['volume_zscore'] = (daily_raw['vol'] - daily_raw['vol_mean']) / daily_raw['vol_std']
    daily_raw = daily_raw.dropna(subset=['price_change_pct', 'volume_zscore', 'volatility'])
    
    print(f"Scenario 1: Full market available stocks: {len(daily_raw)}")
    
    # Scenario 1 Scoring
    results_s1 = _score_daily(target_date, daily_raw, bt.strategy['model_params'])
    s1_signals = results_s1[results_s1['anomaly_score'] >= 90]
    print(f"Scenario 1 (No Filters) -> Signals: {len(s1_signals)}")
    
    # Scenario 2 Filters
    min_history = 120
    min_mv = 100000
    daily_filtered = daily_raw[
        (daily_raw['history_days'] >= min_history) & 
        (daily_raw['total_mv'] >= min_mv)
    ].copy()
    
    print(f"Scenario 2: Filtered market available stocks: {len(daily_filtered)}")
    
    # Scenario 2 Scoring
    results_s2 = _score_daily(target_date, daily_filtered, bt.strategy['model_params'])
    s2_signals = results_s2[results_s2['anomaly_score'] >= 90]
    print(f"Scenario 2 (Filtered) -> Signals: {len(s2_signals)}")
    
    print("\n--- Why did it increase? ---")
    print("IsolationForest scores relative to the population.")
    print(f"Scenario 1 Mean Score: {results_s1['anomaly_score'].mean():.2f}")
    print(f"Scenario 2 Mean Score: {results_s2['anomaly_score'].mean():.2f}")
    
    # Compare common stocks
    common = pd.merge(results_s1, results_s2, on='ts_code', suffixes=('_s1', '_s2'))
    common['diff'] = common['anomaly_score_s2'] - common['anomaly_score_s1']
    print(f"Average score increase for same stocks: {common['diff'].mean():.2f}")
    
    # Sample stock check
    print("\nSample Score Comparison (First 5 stocks in Scenario 2):")
    print(common[['ts_code', 'anomaly_score_s1', 'anomaly_score_s2', 'diff']].head())

if __name__ == "__main__":
    analyze_trade_count()
