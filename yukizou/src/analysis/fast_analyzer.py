import duckdb
import json
import logging
import math
import pandas as pd
from pathlib import Path

# ロギング設定
logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

class FastAnalyzer:
    def __init__(self, db_path: Path, output_dir: Path):
        self.db_path = db_path
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.categories = ["Profitability", "Efficiency", "Solvency", "Growth", "PerShare_CF"]

    def _is_invalid(self, val):
        """None または NaN (Not a Number) かどうかを判定"""
        if val is None: return True
        try:
            if math.isnan(float(val)): return True
        except (ValueError, TypeError):
            return True
        return False

    def score_profitability(self, roe):
        if self._is_invalid(roe): return 5
        if roe > 15: return 10
        if roe > 10: return 8
        if roe > 5: return 6
        if roe > 2: return 4
        return 2

    def score_efficiency_relative(self, turnover, industry_avg):
        if self._is_invalid(turnover) or self._is_invalid(industry_avg) or industry_avg == 0:
            return 5
        # 業界平均に対する倍率
        ratio = turnover / industry_avg
        if ratio > 1.5: return 10
        if ratio > 1.2: return 8
        if ratio > 1.0: return 6
        if ratio > 0.8: return 4
        return 2

    def score_solvency_multi(self, debt_ratio, current_ratio):
        if self._is_invalid(debt_ratio): return 5
        
        # 負債比率ベース
        if debt_ratio < 30: score = 10
        elif debt_ratio < 40: score = 8
        elif debt_ratio < 50: score = 6
        elif debt_ratio < 70: score = 4
        else: score = 2
        
        # 流動比率による補正 (短期支払能力)
        if not self._is_invalid(current_ratio):
            if current_ratio > 200: score = min(10, score + 2)
            elif current_ratio < 100: score = max(1, score - 2)
            
        return score

    def score_growth_quality(self, netprofit_yoy, op_yoy):
        if self._is_invalid(netprofit_yoy): return 5
        
        # 基本は純利益成長率
        if netprofit_yoy > 30: score = 10
        elif netprofit_yoy > 15: score = 8
        elif netprofit_yoy > 5: score = 6
        elif netprofit_yoy > 0: score = 4
        else: score = 2
        
        # 営業利益成長率（本業）との比較による補正
        if not self._is_invalid(op_yoy):
            if op_yoy > netprofit_yoy: # 本業の方が力強い
                score = min(10, score + 1)
            elif op_yoy < 0 and netprofit_yoy > 0: # 本業赤字なのに純利益だけ黒字（資産売却等の疑い）
                score = max(1, score - 2)
                
        return score

    def score_cf(self, ocfps, eps):
        if self._is_invalid(ocfps) or self._is_invalid(eps) or eps == 0: return 5
        ratio = ocfps / eps
        if ratio > 1.2: return 10
        if ratio > 1.0: return 8
        if ratio > 0.8: return 6
        if ratio > 0.5: return 4
        return 2

    def run(self):
        logger.info(f"Connecting to DuckDB: {self.db_path}")
        con = duckdb.connect(str(self.db_path), read_only=True)
        
        # 業界情報と財務指標を取得 (一番新しいデータのみ)
        query = """
            WITH latest_fina AS (
                SELECT *, 
                       ROW_NUMBER() OVER(PARTITION BY ts_code ORDER BY end_date DESC) as rn
                FROM fina_indicator
            )
            SELECT 
                f.ts_code, f.end_date, b.industry,
                f.roe, f.assets_turn, f.debt_to_assets, f.netprofit_yoy, f.ocfps, f.eps,
                f.current_ratio, f.op_yoy
            FROM latest_fina f
            LEFT JOIN stock_basic b ON f.ts_code = b.ts_code
            WHERE f.rn = 1
        """
        df = con.execute(query).df()
        con.close()
        
        logger.info(f"Loaded {len(df)} stocks. Calculating industry averages...")
        
        # 業種別の回転率平均を算出
        industry_avg_turnover = df.groupby('industry')['assets_turn'].mean().to_dict()
        
        logger.info(f"Processing {len(df)} stocks with Ver 2.0 logic...")
        
        results = []
        for _, row in df.iterrows():
            ind_avg = industry_avg_turnover.get(row['industry'], 0.5) # 業界不明なら0.5をデフォに
            
            scores = {
                "Profitability": self.score_profitability(row['roe']),
                "Efficiency":    self.score_efficiency_relative(row['assets_turn'], ind_avg),
                "Solvency":      self.score_solvency_multi(row['debt_to_assets'], row['current_ratio']),
                "Growth":        self.score_growth_quality(row['netprofit_yoy'], row['op_yoy']),
                "PerShare_CF":   self.score_cf(row['ocfps'], row['eps'])
            }
            total_score = sum(scores.values())
            
            # 条件: Forecast(0点扱い)を除いた合計が30点以上
            if total_score >= 30:
                result = {
                    "ts_code": row['ts_code'],
                    "industry": row['industry'],
                    "total_score": total_score,
                    "updated_date": str(row['end_date']),
                    "Profitability": scores["Profitability"],
                    "Efficiency":    scores["Efficiency"],
                    "Solvency":      scores["Solvency"],
                    "Growth":        scores["Growth"],
                    "PerShare_CF":   scores["PerShare_CF"]
                }
                results.append(result)
        
        # スコア順にソートしてDataFrame作成
        df_results = pd.DataFrame(results)
        if not df_results.empty:
            df_results = df_results.sort_values(by='total_score', ascending=False)
            
            # 結果保存 (CSV)
            output_path = self.output_dir / "high_score_stocks.csv"
            df_results.to_csv(output_path, index=False, encoding="utf-8-sig")
            
            logger.info(f"Ver 2.0 Done! Found {len(df_results)} stocks. Saved to {output_path}")
        else:
            logger.warning("No high-score stocks found with Ver 2.0 logic.")

if __name__ == "__main__":
    project_root = Path(__file__).resolve().parent.parent.parent
    db_file = project_root.parent / "shared_data" / "analysis.duckdb"
    out_dir = project_root.parent / "shared_data" / "analysis"
    
    analyzer = FastAnalyzer(db_file, out_dir)
    analyzer.run()
