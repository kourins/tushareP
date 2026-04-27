import duckdb
import traceback

try:
    con = duckdb.connect('../shared_data/raw.duckdb', read_only=True)
    
    # 1. Check raw table top pct_chg
    print("--- Top 10 Highest pct_chg in raw 'daily' table ---")
    raw_top = con.execute("SELECT trade_date, ts_code, close, pct_chg FROM daily ORDER BY pct_chg DESC LIMIT 10").df()
    print(raw_top)
    
    # 2. Check if history_days filtering is actually working or if those outliers have > 120 days history
    print("\n--- Outliers with history_days >= 120 ---")
    sql = """
    WITH calculated AS (
        SELECT 
            trade_date, ts_code, close, pct_chg,
            COUNT(close) OVER(PARTITION BY ts_code ORDER BY trade_date ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) as history_days
        FROM daily
    )
    SELECT trade_date, ts_code, close, pct_chg, history_days
    FROM calculated
    WHERE history_days >= 120
    ORDER BY pct_chg DESC
    LIMIT 10;
    """
    filtered_top = con.execute(sql).df()
    print(filtered_top)
    
except Exception as e:
    traceback.print_exc()

