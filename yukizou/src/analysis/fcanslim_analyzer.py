import duckdb
import logging
import math
import pandas as pd
from pathlib import Path

# ロギング設定
logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

class FcanslimAnalyzer:
    def __init__(self, db_path: Path, output_dir: Path):
        self.db_path = db_path
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def _is_invalid(self, val):
        if val is None: return True
        try:
            if math.isnan(float(val)): return True
        except (ValueError, TypeError):
            return True
        return False

    def score_eps_power(self, eps, max_eps):
        """1. EPS Power (C/A)"""
        if self._is_invalid(eps): return 2
        if eps <= 0: return 2
        
        # 過去最高益更新チェック
        if not self._is_invalid(max_eps) and eps >= max_eps:
            return 10
        
        if eps > 1.0: return 8
        if eps > 0.5: return 6
        if eps > 0.1: return 4
        return 4

    def score_roe_quality(self, roe):
        """2. Quality (ROE)"""
        if self._is_invalid(roe): return 2
        if roe > 17: return 10
        if roe > 14: return 8
        if roe > 11: return 6
        if roe > 8:  return 4
        return 2

    def score_margin(self, op_margin):
        """3. Margin (Operating Margin)"""
        if self._is_invalid(op_margin): return 2
        if op_margin > 20: return 10
        if op_margin > 15: return 8
        if op_margin > 10: return 6
        if op_margin > 5:  return 4
        return 2

    def score_safety(self, current_ratio):
        """4. Debt/Safety (Current Ratio)"""
        if self._is_invalid(current_ratio): return 2
        # Tushareのcurrent_ratioは「倍率」表記 (例: 2.0 = 200%)
        if current_ratio > 2.0: return 10
        if current_ratio > 1.5: return 8
        if current_ratio > 1.2: return 6
        if current_ratio > 1.0: return 4
        return 2


    def score_cash_conversion(self, ocfps, eps):
        """5. Cash (Cash Conversion)"""
        if self._is_invalid(ocfps) or self._is_invalid(eps) or eps <= 0: return 2
        ratio = ocfps / eps
        if ratio > 1.2: return 10
        if ratio > 1.0: return 8
        if ratio > 0.8: return 6
        if ratio > 0.5: return 4
        return 2

    def run(self):
        logger.info(f"Connecting to DuckDB: {self.db_path}")
        con = duckdb.connect(str(self.db_path), read_only=True)
        
        # 過去最高EPSを算出
        logger.info("Calculating historical max EPS...")
        peak_eps_df = con.execute("""
            SELECT ts_code, MAX(eps) as max_eps 
            FROM fina_indicator 
            GROUP BY ts_code
        """).df()
        
        # 最新データを取得
        logger.info("Fetching latest financial indicators...")
        query = """
            WITH latest_fina AS (
                SELECT *, 
                       ROW_NUMBER() OVER(PARTITION BY ts_code ORDER BY end_date DESC) as rn
                FROM fina_indicator
            )
            SELECT 
                f.ts_code, f.end_date, b.name, b.industry,
                f.eps, f.roe, f.op_of_gr, f.current_ratio, f.ocfps
            FROM latest_fina f
            LEFT JOIN stock_basic b ON f.ts_code = b.ts_code
            WHERE f.rn = 1
        """
        df = con.execute(query).df()
        con.close()
        
        # マージ
        df = df.merge(peak_eps_df, on='ts_code', how='left')
        
        logger.info(f"Processing {len(df)} stocks with Fcanslim logic...")
        
        results = []
        for _, row in df.iterrows():
            scores = {
                "EPS_Power":       self.score_eps_power(row['eps'], row['max_eps']),
                "ROE_Quality":     self.score_roe_quality(row['roe']),
                "Margin":          self.score_margin(row['op_of_gr']),
                "Safety":          self.score_safety(row['current_ratio']),
                "Cash_Conversion": self.score_cash_conversion(row['ocfps'], row['eps'])
            }
            total_score = sum(scores.values())
            
            result = {
                "ts_code": row['ts_code'],
                "name": row['name'],
                "industry": row['industry'],
                "total_score": total_score,
                "updated_date": str(row['end_date']),
                **scores,
                # 計算用生データ
                "eps": row['eps'],
                "max_eps": row['max_eps'],
                "roe": row['roe'],
                "op_margin": row['op_of_gr'],
                "current_ratio": row['current_ratio'],
                "ocfps": row['ocfps']
            }
            results.append(result)
        
        # DataFrame作成
        df_results = pd.DataFrame(results)
        if not df_results.empty:
            # スコア順にソート
            df_results = df_results.sort_values(by='total_score', ascending=False)
            
            # 1. 結果保存 (CSV - スコアのみ)
            score_cols = ['ts_code', 'name', 'industry', 'total_score', 'updated_date', 
                          'EPS_Power', 'ROE_Quality', 'Margin', 'Safety', 'Cash_Conversion']
            output_path = self.output_dir / "fcanslim_results.csv"
            df_results[score_cols].to_csv(output_path, index=False, encoding="utf-8-sig")
            
            # 2. 指標保存 (CSV - 内部計算値)
            indicator_cols = ['ts_code', 'name', 'industry', 'updated_date', 
                              'eps', 'max_eps', 'roe', 'op_margin', 'current_ratio', 'ocfps']
            indicator_path = self.output_dir / "fcanslim_indicators.csv"
            df_results[indicator_cols].to_csv(indicator_path, index=False, encoding="utf-8-sig")

            logger.info(f"Fcanslim Done! Results: {output_path}, Indicators: {indicator_path}")

            
            # 上位を表示
            print("\nTop 10 Fcanslim Strong Stocks:")
            print(df_results[['ts_code', 'name', 'total_score', 'industry']].head(10).to_string(index=False))
        else:
            logger.warning("No stocks processed.")

if __name__ == "__main__":
    project_root = Path(__file__).resolve().parent.parent.parent
    db_file = project_root.parent / "shared_data" / "analysis.duckdb"
    out_dir = project_root.parent / "shared_data" / "analysis"
    
    analyzer = FcanslimAnalyzer(db_file, out_dir)
    analyzer.run()
