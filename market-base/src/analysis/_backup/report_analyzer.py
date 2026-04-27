import os
import json
import logging
import pandas as pd
from pathlib import Path

# プロジェクトルートの設定
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class ReportAnalyzer:
    def __init__(self, project_root=None):
        self.project_root = Path(project_root) if project_root else PROJECT_ROOT
        self.raw_dir = self.project_root / "data" / "rawdata"
        self.analysis_dir = self.project_root / "data" / "analysis"
        
        # カテゴリーとカラムの定義
        self.category_configs = {
            "profitability": ["quarter", "org_name", "op_rt", "op_pr", "tp", "np", "eps"],
            "efficiency": ["quarter", "org_name", "pe", "roe", "ev_ebitda", "rd"],
            "investment": ["quarter", "org_name", "rating", "max_price", "min_price"]
        }
        
        # 日本語名の定義
        self.column_names_ja = {
            "quarter": "四半期",
            "org_name": "証券会社",
            "op_rt": "営業収入",
            "op_pr": "営業利益",
            "tp": "税引前利益",
            "np": "純利益",
            "eps": "1株当たり利益",
            "pe": "PEレシオ",
            "roe": "ROE",
            "ev_ebitda": "EV/EBITDA",
            "rd": "研究開発費",
            "rating": "投資判断",
            "max_price": "目標株価(最大)",
            "min_price": "目標株価(最小)"
        }

    def run(self, symbols=None):
        """メイン実行メソッド"""
        logger.info(">>> Starting Analyst Report Analysis (With JA names) <<<")
        
        if symbols:
            target_symbols = [symbols] if isinstance(symbols, str) else symbols
        else:
            target_symbols = []
            if not self.raw_dir.exists():
                logger.error(f"Raw data directory not found: {self.raw_dir}")
                return
            
            for d in self.raw_dir.iterdir():
                if d.is_dir() and (d / "report_rc.csv").exists():
                    target_symbols.append(d.name)
        
        logger.info(f"Target stocks found: {len(target_symbols)}")
        
        count = 0
        for symbol in target_symbols:
            if self._process_single_stock(symbol):
                count += 1
        
        logger.info(f">>> Analysis Completed. Processed {count} stocks. <<<")

    def _process_single_stock(self, symbol):
        """個別銘柄のレポート分析（日本語名付き1レコード1行形式）"""
        csv_file = self.raw_dir / symbol / "report_rc.csv"
        output_file = self.analysis_dir / symbol / "report_analysis.json"
        
        try:
            df = pd.read_csv(csv_file, encoding='utf-8-sig')
            if df.empty:
                return False
            
            # 最新のレポートを優先
            df['report_date'] = df['report_date'].astype(str)
            df = df.sort_values('report_date', ascending=False)
            df = df.drop_duplicates(subset=['org_name', 'quarter'], keep='first')
            
            # 最終的な表示順を Quarter(降順), Org(昇順) にソート
            df = df.sort_values(['quarter', 'org_name'], ascending=[False, True])
            
            # クリーンアップ関数
            def clean_val(val):
                if pd.isna(val): return None
                try:
                    return float(val) if isinstance(val, (int, float, str)) and str(val).replace('.','',1).isdigit() else val
                except:
                    return val

            # カスタムJSON文字列の構築
            json_parts = ["{\n"]
            
            cat_keys = list(self.category_configs.keys())
            for i, cat_name in enumerate(cat_keys):
                cols = self.category_configs[cat_name]
                cols_ja = [self.column_names_ja.get(c, c) for c in cols]
                
                json_parts.append(f'    "{cat_name}": {{\n')
                json_parts.append(f'        "columns": {json.dumps(cols, ensure_ascii=False)},\n')
                json_parts.append(f'        "column_names_ja": {json.dumps(cols_ja, ensure_ascii=False)},\n')
                json_parts.append('        "data": [\n')
                
                rows_data = []
                for _, row in df.iterrows():
                    row_values = [clean_val(row.get(col)) for col in cols]
                    rows_data.append("            " + json.dumps(row_values, ensure_ascii=False))
                
                json_parts.append(",\n".join(rows_data))
                json_parts.append('\n        ]\n    }')
                
                if i < len(cat_keys) - 1:
                    json_parts.append(",\n")
                else:
                    json_parts.append("\n")
            
            json_parts.append("}")
            
            # 保存
            output_file.parent.mkdir(parents=True, exist_ok=True)
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write("".join(json_parts))
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to analyze reports for {symbol}: {e}")
            return False

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--symbol", help="Specific stock symbol to analyze")
    args = parser.parse_args()
    
    analyzer = ReportAnalyzer()
    analyzer.run(symbols=args.symbol)
