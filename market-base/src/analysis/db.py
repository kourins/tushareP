"""
src/analysis/db.py
==================
analysis.duckdb — 分析結果DB（2次データ層）の接続・スキーマ定義モジュール

【アクセスルール】
  - analysis.duckdb への書き込み : src/analysis/ 配下の各アナライザーのみ
  - analysis.duckdb の読み込み   : src/web/ および src/core/lib/ から参照可
  - raw.duckdb へのアクセス  : src/analysis/ 配下からのみ。web/core からは禁止

【DB配置】
  data/analysis.duckdb  (携帯可能・NAS/クラウドへコピー配布可)
"""

from pathlib import Path
import duckdb
import logging

# ---------------------------------------------------------------------------
# パス定義
# ---------------------------------------------------------------------------
_HERE = Path(__file__).resolve()
PROJECT_ROOT = _HERE.parent.parent.parent

# 生データDB（読み取り専門 / src/analysis/ からのみアクセス可）
TUSHARE_DB_PATH = PROJECT_ROOT.parent / "shared_data" / "raw.duckdb"

# 分析結果DB（本モジュールで書き込み、web/core は読み取りのみ）
ANALYSIS_DB_PATH = PROJECT_ROOT.parent / "shared_data" / "analysis.duckdb"


def get_tushare_conn(read_only: bool = True) -> duckdb.DuckDBPyConnection:
    """生データDB への接続を返す（デフォルト読み取り専用）。"""
    return duckdb.connect(str(TUSHARE_DB_PATH), read_only=read_only)


def get_analysis_conn(read_only: bool = False) -> duckdb.DuckDBPyConnection:
    """分析結果DB への接続を返す。"""
    ANALYSIS_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(ANALYSIS_DB_PATH), read_only=read_only)


# ---------------------------------------------------------------------------
# analysis.duckdb スキーマ定義
# ---------------------------------------------------------------------------
_SCHEMA_SQL = """
-- ① 株価時系列（MA・調整済み株価）
CREATE TABLE IF NOT EXISTS stock_analysis (
    ts_code      VARCHAR,
    trade_date   VARCHAR,
    open         DOUBLE,
    high         DOUBLE,
    low          DOUBLE,
    close        DOUBLE,
    adj_close    DOUBLE,
    vol          DOUBLE,
    amount       DOUBLE,
    ma5          DOUBLE,
    ma10         DOUBLE,
    ma20         DOUBLE,
    ma60         DOUBLE,
    ma120        DOUBLE,
    ma200        DOUBLE,
    turnover_rate DOUBLE,
    float_share  DOUBLE,
    calculated_at VARCHAR,
    PRIMARY KEY (ts_code, trade_date)
);

-- ② CANSLIM 抽出データ
CREATE TABLE IF NOT EXISTS canslim (
    trade_date          VARCHAR,
    ts_code             VARCHAR,
    symbol              VARCHAR,
    
    eps_yoy             DOUBLE,
    netprofit_yoy       DOUBLE,
    
    roe                 DOUBLE,
    eps_growth_3yr      DOUBLE,
    
    current_price       DOUBLE,
    high_52w            DOUBLE,
    pct_from_high       DOUBLE,
    
    vol_50d_avg         DOUBLE,
    vol_surge_ratio     DOUBLE,
    
    stock_1y_return     DOUBLE,
    index_1y_return     DOUBLE,
    relative_return     DOUBLE,
    
    inst_count          INTEGER,
    inst_change         INTEGER,
    
    market_trend        VARCHAR,
    dist_days           INTEGER,
    
    PRIMARY KEY (trade_date, ts_code, symbol)
);

-- ⑤ AI分析結果
CREATE TABLE IF NOT EXISTS ai_analysis (
    ts_code          VARCHAR PRIMARY KEY,
    name             VARCHAR,
    updated_date     VARCHAR,
    analysis_summary JSON,
    market_context   JSON,
    profitability    JSON,
    efficiency       JSON,
    solvency         JSON,
    growth           JSON,
    per_share_cf     JSON,
    forecast         JSON
);
"""


def init_schema():
    """analysis.duckdb にテーブルが存在しなければ作成する。"""
    con = get_analysis_conn()
    try:
        con.execute(_SCHEMA_SQL)
        logging.info(f"analysis.duckdb schema initialized: {ANALYSIS_DB_PATH}")
    except Exception as e:
        logging.error(f"Failed to initialize analysis.duckdb schema: {e}")
        raise
    finally:
        con.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s - %(message)s")
    init_schema()
    print(f"analysis.duckdb ready at: {ANALYSIS_DB_PATH}")
