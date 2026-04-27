import duckdb
import time

sql = """
WITH recent_dates AS (
    SELECT DISTINCT trade_date FROM daily
    WHERE trade_date <= 20260403
    -- LIMIT removed for full training
),
target_data AS (
    SELECT d.trade_date, d.ts_code, d.close, d.vol, d.pct_chg, d.amount
    FROM daily d
    INNER JOIN recent_dates rd ON d.trade_date = rd.trade_date
),
calculated AS (
    SELECT 
        d.trade_date, 
        d.ts_code, 
        d.close, 
        d.vol,
        (d.pct_chg / 100.0) AS price_change_pct,
        AVG(d.vol) OVER w_vol_long AS vol_mean,
        STDDEV_SAMP(d.vol) OVER w_vol_long AS vol_std,
        STDDEV_SAMP(d.pct_chg / 100.0) OVER w_vol_short AS short_volatility,
        STDDEV_SAMP(d.pct_chg / 100.0) OVER w_vol_long AS long_volatility,
        COUNT(d.close) OVER w_history AS history_days,
        AVG(d.amount) OVER w_vol_short AS avg_amount
    FROM target_data d
    WINDOW 
        w_history AS (PARTITION BY d.ts_code ORDER BY d.trade_date ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW),
        w_vol_long AS (PARTITION BY d.ts_code ORDER BY d.trade_date ROWS BETWEEN 29 PRECEDING AND CURRENT ROW),
        w_vol_short AS (PARTITION BY d.ts_code ORDER BY d.trade_date ROWS BETWEEN 4 PRECEDING AND CURRENT ROW)
)
SELECT COUNT(*) FROM calculated 
WHERE trade_date BETWEEN 19910101 AND 20260403
  AND long_volatility IS NOT NULL
  AND vol_std IS NOT NULL
  AND history_days >= 120
  AND avg_amount >= 1000;
"""

print("Running...")
t0 = time.time()
con = duckdb.connect('../shared_data/raw.duckdb', read_only=True)
res = con.execute(sql).fetchall()
print(f"Result: {res}, Time: {time.time() - t0:.2f}s")
