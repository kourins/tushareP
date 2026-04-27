import duckdb
import json
import logging
from pathlib import Path
from typing import Dict, Optional, List, Union

logger = logging.getLogger(__name__)

class DataAdapter:
    """
    DuckDB (analysis.duckdb) から読み込み、
    LLMへ投入するための財務データJSON構造を構築するアダプター。
    """
    def __init__(self, db_path: Union[str, Path]):
        self.db_path = Path(db_path)
        if not self.db_path.exists():
            raise FileNotFoundError(f"Database not found at: {self.db_path}")

    def get_financial_data(self, ts_code: str, limit: int = 1) -> Optional[Dict]:
        """
        指定した銘柄の最新財務指標(fina_indicator)等を取得し、
        LLMのプロンプトに適したJSONフォーマットに変換して返す。
        （※現状はfina_indicatorテーブルを想定）
        """
        try:
            # 読み取り専用で接続
            with duckdb.connect(str(self.db_path), read_only=True) as con:
                # raw.duckdb を raw_db としてアタッチ（View参照用）
                raw_db_path = self.db_path.parent / "raw.duckdb"
                if raw_db_path.exists():
                    try:
                        con.execute(f"ATTACH '{raw_db_path}' AS raw_db (READ_ONLY)")
                    except Exception:
                        pass

                # 必要なテーブルが存在するか確認
                tables = con.execute("SHOW TABLES").fetchall()
                table_names = [t[0] for t in tables]
                
                if "fina_indicator" not in table_names:
                    logger.error("Table 'fina_indicator' not found in duckdb.")
                    return None

                # 分析に必要なカラムのみに絞ることで、LLMの入力トークンを激減させる
                query = f"""
                    SELECT 
                        ts_code, end_date, 
                        roe, roa, netprofit_margin, grossprofit_margin AS gross_margin, 
                        assets_turn, ar_turn, ca_turn, 
                        current_ratio, quick_ratio, debt_to_assets, eqt_to_debt, 
                        basic_eps_yoy, netprofit_yoy, op_yoy, ocf_yoy, 
                        bps, ocfps, fcff_ps, eps 
                    FROM fina_indicator 
                    WHERE ts_code = '{ts_code}' 
                    ORDER BY end_date DESC 
                    LIMIT {limit}
                """
                df = con.execute(query).df()
                
                if df.empty:
                    logger.warning(f"No financial data found for {ts_code}")
                    return None
                    
                # DataFrameの1行目を辞書に変換 (LLM入力用ダミー整形)
                # 以後、必要に応じて複数テーブルのJOIN結果をネストしたJSONに組み立てる処理をここに実装する
                record = df.iloc[0].to_dict()
                
                # datetimeなどのシリアライズ不可能な型が含まれる場合を考慮して文字列化
                for k, v in record.items():
                    if not isinstance(v, (int, float, str, bool, type(None))):
                        record[k] = str(v)
                        
                return record
                
        except Exception as e:
            logger.error(f"Failed to fetch data from DuckDB for {ts_code}: {e}")
            return None

    def get_all_symbols(self) -> List[str]:
        """
        DuckDBの fina_indicator テーブルから一意の銘柄コード（ts_code）一覧を取得する。
        """
        try:
            with duckdb.connect(str(self.db_path), read_only=True) as con:
                # 必要なテーブルが存在するか確認
                tables = con.execute("SHOW TABLES").fetchall()
                table_names = [t[0] for t in tables]
                
                if "fina_indicator" not in table_names:
                    logger.error("Table 'fina_indicator' not found in duckdb.")
                    return []
                    
                # ts_codeの一覧を取得
                query = "SELECT DISTINCT ts_code FROM fina_indicator ORDER BY ts_code"
                result = con.execute(query).fetchall()
                
                # [('000001.SZ',), ('000002.SZ',), ...] => ['000001.SZ', '000002.SZ', ...]
                return [row[0] for row in result]
                
        except Exception as e:
            logger.error(f"Failed to fetch symbols from DuckDB: {e}")
            return []
