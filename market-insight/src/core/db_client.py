import duckdb
import pandas as pd
import streamlit as st
from pathlib import Path
from typing import Optional, Tuple
from datetime import date

# DBファイルの配置先 (shared_data/analysis.duckdb)
DB_PATH = Path(__file__).resolve().parent.parent.parent.parent / "shared_data" / "analysis.duckdb"

def get_connection():
    """読み取り専用でDuckDBに接続し、raw_dbをアタッチする"""
    if not DB_PATH.exists():
        raise FileNotFoundError(f"Database file not found: {DB_PATH}. 请运行 market-base batch & analysis.")
    
    con = duckdb.connect(str(DB_PATH), read_only=True)
    
    con = duckdb.connect(str(DB_PATH), read_only=True)
    return con

@st.cache_data(ttl=3600)  # 1時間キャッシュ（DBファイルが更新された場合はキャッシュクリアを推奨）
def get_stock_list() -> pd.DataFrame:
    """
    全銘柄のリスト（マスタ）を取得する
    サイドバーの検索・選択用。
    """
    try:
        with get_connection() as con:
            query = """
                SELECT ts_code, symbol, name, market, industry, list_date
                FROM stock_basic
                WHERE list_status = 'L'
                ORDER BY ts_code
            """
            return con.execute(query).fetchdf()
    except Exception as e:
        st.error(f"銘柄リスト取得エラー: {e}")
        return pd.DataFrame()

@st.cache_data(ttl=3600)
def get_stock_data(ts_code: str, limit: int = 500) -> pd.DataFrame:
    """
    指定銘柄の過去N日分の株価・テクニカル指標を取得する
    チャート表示用。
    """
    try:
        with get_connection() as con:
            query = f"""
                SELECT *
                FROM dailyList
                WHERE ts_code = '{ts_code}'
                ORDER BY trade_date DESC
                LIMIT {limit}
            """
            df = con.execute(query).fetchdf()
            # 古い順（時系列の昇順）に戻して返す
            return df.sort_values('trade_date', ascending=True).reset_index(drop=True)
    except Exception as e:
        st.error(f"株価データ取得エラー ({ts_code}): {e}")
        return pd.DataFrame()

@st.cache_data(ttl=3600)
def get_financial_indicators(ts_code: str, limit: int = 20) -> pd.DataFrame:
    """
    指定銘柄の直近N件の財務データ（fina_indicator）を取得する
    業績の推移、利益状況の分析用。
    """
    try:
        with get_connection() as con:
            query = f"""
                SELECT *
                FROM fina_indicator
                WHERE ts_code = '{ts_code}'
                ORDER BY end_date DESC
                LIMIT {limit}
            """
            df = con.execute(query).fetchdf()
            return df.sort_values('end_date', ascending=True).reset_index(drop=True)
    except Exception as e:
        st.error(f"財務データ取得エラー ({ts_code}): {e}")
        return pd.DataFrame()

@st.cache_data(ttl=3600)
def get_express_data(ts_code: str, limit: int = 10) -> pd.DataFrame:
    """
    指定銘柄の業績速報履歴を取得する (analysis.duckdb に存在しない場合は空を返す)
    """
    try:
        with get_connection() as con:
            # テーブル存在チェック
            table_exists = con.execute("SELECT count(*) FROM information_schema.tables WHERE table_name='express'").fetchone()[0]
            if not table_exists:
                return pd.DataFrame()
                
            query = f"SELECT * FROM express WHERE ts_code='{ts_code}' ORDER BY end_date DESC LIMIT {limit}"
            df = con.execute(query).fetchdf()
            return df.sort_values('end_date', ascending=True).reset_index(drop=True)
    except Exception:
        return pd.DataFrame()

@st.cache_data(ttl=3600)
def get_forecast_data(ts_code: str, limit: int = 10) -> pd.DataFrame:
    """
    指定銘柄の業績予想履歴を取得する (analysis.duckdb に存在しない場合は空を返す)
    """
    try:
        with get_connection() as con:
            # テーブル存在チェック
            table_exists = con.execute("SELECT count(*) FROM information_schema.tables WHERE table_name='forecast'").fetchone()[0]
            if not table_exists:
                return pd.DataFrame()
            query = f"SELECT * FROM forecast WHERE ts_code='{ts_code}' ORDER BY end_date DESC LIMIT {limit}"
            df = con.execute(query).fetchdf()
            return df.sort_values('end_date', ascending=True).reset_index(drop=True)
    except Exception:
        return pd.DataFrame()

@st.cache_data(ttl=3600)
def get_last_forecast(ts_code: str) -> dict:
    df = get_forecast_data(ts_code, limit=1)
    if not df.empty:
        return df.iloc[-1].to_dict() # sort_values('end_date') is ascending, so latest is last
    return {}

@st.cache_data(ttl=3600)
def get_last_express(ts_code: str) -> dict:
    df = get_express_data(ts_code, limit=1)
    if not df.empty:
        return df.iloc[-1].to_dict()
    return {}

def get_date_range() -> Tuple[Optional[date], Optional[date]]:
    """dailyList テーブルの Min / Max trade_date を取得する"""
    try:
        with get_connection() as con:
            res = con.execute("SELECT MIN(trade_date), MAX(trade_date) FROM dailyList").fetchone()
            if res and res[0] and res[1]:
                # YYYYMMDD (int/str) -> date オブジェクト
                d_min = pd.to_datetime(str(res[0]), format='%Y%m%d').date()
                d_max = pd.to_datetime(str(res[1]), format='%Y%m%d').date()
                return d_min, d_max
    except Exception as e:
        st.error(f"日付範囲取得エラー: {e}")
    return None, None

def get_top_stocks_by_amount(min_amount: float = 1e9) -> pd.DataFrame:
    """
    最新取引日において売買代金が指定額（デフォルト10億元）を超える銘柄一覧を取得。
    stock_basic と結合して情報を補完し、金額降順で返す。
    """
    try:
        with get_connection() as con:
            # 最新の取引日をサブクエリで取得
            # ユーザーの指摘通り、analysis.duckdb の amount は既に「億元」単位であるため、
            # 10億元 = 10.0 と比較する。
            amount_threshold = min_amount / 1e8
            
            query = f"""
                SELECT 
                    d.ts_code, 
                    s.symbol, 
                    s.name, 
                    s.industry, 
                    s.market, 
                    d.close as adj_close, 
                    d.vol, 
                    d.amount, 
                    d.turnover_rate
                FROM dailyList d
                JOIN stock_basic s ON d.ts_code = s.ts_code
                WHERE d.trade_date = (SELECT MAX(trade_date) FROM dailyList)
                  AND d.amount >= {amount_threshold}
                ORDER BY d.amount DESC
            """
            return con.execute(query).fetchdf()
    except Exception as e:
        st.error(f"銘柄リスト取得エラー: {e}")
        return pd.DataFrame()

def get_stock_basic_info(ts_code: str) -> dict:
    """銘柄の基本情報（名称、市場、業種など）を取得する"""
    try:
        with get_connection() as con:
            query = f"SELECT * FROM stock_basic WHERE ts_code = '{ts_code}'"
            df = con.execute(query).fetchdf()
            return df.iloc[0].to_dict() if not df.empty else {}
    except Exception as e:
        st.error(f"Error fetching basic info: {e}")
        return {}

@st.cache_data(ttl=3600)
def get_latest_daily_basic(ts_code: str) -> dict:
    """最新の株価・指標情報を取得する"""
    try:
        with get_connection() as con:
            query = f"""
                SELECT * FROM dailyList 
                WHERE ts_code = '{ts_code}' 
                ORDER BY trade_date DESC LIMIT 1
            """
            df = con.execute(query).fetchdf()
            return df.iloc[0].to_dict() if not df.empty else {}
    except Exception as e:
        st.error(f"Error fetching latest daily: {e}")
        return {}

@st.cache_data(ttl=3600)
def get_financial_trends(ts_code: str, limit: int = 8) -> pd.DataFrame:
    """
    売上、利益、マージン、FCFなどのトレンドデータを取得する
    """
    try:
        with get_connection() as con:
            query = f"""
                SELECT 
                    f.end_date,
                    f.roe,
                    f.roa,
                    f.netprofit_margin,
                    f.grossprofit_margin,
                    f.fcff,
                    i.revenue,
                    i.total_revenue,
                    i.oper_cost,
                    i.operate_profit,
                    i.n_income as net_profit,
                    i.sell_exp,
                    i.admin_exp,
                    i.fin_exp,
                    c.n_cashflow_act as ocf,
                    b.money_cap as cash,
                    b.st_borr,
                    b.lt_borr,
                    b.total_assets,
                    b.oth_receiv,
                    b.oth_payable
                FROM fina_indicator f
                LEFT JOIN income i ON f.ts_code = i.ts_code AND f.end_date = i.end_date
                LEFT JOIN cashflow c ON f.ts_code = c.ts_code AND f.end_date = c.end_date
                LEFT JOIN balancesheet b ON f.ts_code = b.ts_code AND f.end_date = b.end_date
                WHERE f.ts_code = '{ts_code}'
                ORDER BY f.end_date DESC
                LIMIT {limit}
            """
            df = con.execute(query).fetchdf()
            return df.sort_values('end_date').reset_index(drop=True)
    except Exception as e:
        st.error(f"Error fetching financial trends: {e}")
        return pd.DataFrame()

@st.cache_data(ttl=3600)
def get_financial_analysis_data(ts_code: str, limit: int = 120) -> pd.DataFrame:
    """
    4つの視点（投資家・債権者・経営者・M&A）の分析に必要な全指標を取得する
    """
    try:
        with get_connection() as con:
            query = f"""
                SELECT 
                    f.end_date,
                    -- Investor
                    f.eps, f.dt_eps, f.basic_eps_yoy, f.dt_eps_yoy,
                    f.roe, f.roe_waa, f.roe_yearly, f.q_roe,
                    f.fcfe_ps, f.fcff_ps, f.gross_margin, f.netprofit_margin,
                    f.extra_item, f.profit_dedt,
                    
                    -- Creditor
                    f.debt_to_assets, f.debt_to_eqt, f.current_ratio, f.quick_ratio,
                    f.ocf_to_debt, f.ocf_to_shortdebt, f.cash_ratio,
                    
                    -- Management
                    f.ca_turn, f.fa_turn, f.q_ocf_to_sales,
                    f.ar_turn, f.assets_turn,
                    i.rd_exp, i.total_revenue, i.n_income,
                    
                    -- Structural / Macro
                    f.ca_to_assets, f.nca_to_assets, f.tr_yoy, f.or_yoy,
                    
                    -- M&A
                    f.ebitda, f.ebit, f.fcff, f.tangible_asset,
                    f.working_capital, f.assets_to_eqt
                    
                FROM fina_indicator f
                LEFT JOIN income i ON f.ts_code = i.ts_code AND f.end_date = i.end_date
                WHERE f.ts_code = '{ts_code}'
                ORDER BY f.end_date DESC
                LIMIT {limit}
            """
            df = con.execute(query).fetchdf()
            return df.sort_values('end_date').reset_index(drop=True)
    except Exception as e:
        st.error(f"Error fetching financial analysis data: {e}")
        return pd.DataFrame()

@st.cache_data(ttl=3600)
def get_statement_summary(ts_code: str, limit: int = 4) -> dict:
    """BS/PL/CFの要約データを取得する"""
    try:
        with get_connection() as con:
            # BS
            bs_query = f"SELECT * FROM balancesheet WHERE ts_code = '{ts_code}' ORDER BY end_date DESC LIMIT {limit}"
            df_bs = con.execute(bs_query).fetchdf()
            # PL
            pl_query = f"SELECT * FROM income WHERE ts_code = '{ts_code}' ORDER BY end_date DESC LIMIT {limit}"
            df_pl = con.execute(pl_query).fetchdf()
            # CF
            cf_query = f"SELECT * FROM cashflow WHERE ts_code = '{ts_code}' ORDER BY end_date DESC LIMIT {limit}"
            df_cf = con.execute(cf_query).fetchdf()
            
            return {
                "balancesheet": df_bs,
                "income": df_pl,
                "cashflow": df_cf
            }
    except Exception as e:
        st.error(f"Error fetching statement summary: {e}")
        return {}

@st.cache_data(ttl=3600)
def get_related_party_ratio(ts_code: str) -> float:
    """fina_mainbz から関連取引の比率を推定する"""
    try:
        with get_connection() as con:
            # 最新の決算期の売上合計を取得
            rev_query = f"SELECT SUM(bz_sales) FROM fina_mainbz WHERE ts_code='{ts_code}' AND bz_sales > 0 AND end_date = (SELECT MAX(end_date) FROM fina_mainbz WHERE ts_code='{ts_code}')"
            total_rev = con.execute(rev_query).fetchone()[0] or 1.0
            
            # 関連取引（"关联"を含む項目）の絶対値合計を取得
            rel_query = f"SELECT SUM(ABS(bz_sales)) FROM fina_mainbz WHERE ts_code='{ts_code}' AND bz_item LIKE '%关联%' AND end_date = (SELECT MAX(end_date) FROM fina_mainbz WHERE ts_code='{ts_code}')"
            related_sales = con.execute(rel_query).fetchone()[0] or 0.0
            
            return (related_sales / total_rev) * 100
    except Exception:
        return 0.0

@st.cache_data(ttl=3600)
def get_industry_stats(industry: str) -> dict:
    """指定業種の平均指標（最新決算時点）を取得する"""
    try:
        with get_connection() as con:
            query = f"""
                SELECT 
                    AVG(f.roe) as roe,
                    AVG(f.netprofit_margin) as netprofit_margin,
                    AVG(f.debt_to_assets) as debt_to_assets
                FROM fina_indicator f
                JOIN stock_basic s ON f.ts_code = s.ts_code
                WHERE s.industry = '{industry}' 
                  AND f.end_date = (SELECT MAX(end_date) FROM fina_indicator)
            """
            df = con.execute(query).fetchdf()
            return df.iloc[0].to_dict() if not df.empty else {}
    except Exception:
        return {}

@st.cache_data(ttl=3600)
def get_market_stats() -> dict:
    """市場全体の平均指標を取得する"""
    try:
        with get_connection() as con:
            query = """
                SELECT 
                    AVG(roe) as roe,
                    AVG(netprofit_margin) as netprofit_margin
                FROM fina_indicator
                WHERE end_date = (SELECT MAX(end_date) FROM fina_indicator)
            """
            df = con.execute(query).fetchdf()
            return df.iloc[0].to_dict() if not df.empty else {}
    except Exception:
        return {}

@st.cache_data(ttl=3600)
def get_ah_comparison(ts_code: str) -> dict:
    """A株・H株の価格・プレミアム比較を取得する"""
    try:
        with get_connection() as con:
            query = f"SELECT * FROM stk_ah_comparison WHERE ts_code = '{ts_code}' ORDER BY trade_date DESC LIMIT 1"
            df = con.execute(query).fetchdf()
            return df.iloc[0].to_dict() if not df.empty else {}
    except Exception:
        return {}

@st.cache_data(ttl=3600)
def get_forex_exposure(ts_code: str, limit: int = 4) -> pd.DataFrame:
    """為替差損益の推移を取得する"""
    try:
        with get_connection() as con:
            query = f"SELECT end_date, forex_gain, n_income FROM income WHERE ts_code = '{ts_code}' ORDER BY end_date DESC LIMIT {limit}"
            df = con.execute(query).fetchdf()
            return df.sort_values('end_date')
    except Exception:
        return pd.DataFrame()
