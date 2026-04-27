import pandas as pd
import numpy as np
import logging
import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

class SurvivalVolumeAnalyzer:
    """
    Analyzes 'Survival Volume' (True Support/Resistance) based on turnover rates.
    """
    
    def __init__(self, project_root: Path, turnover_threshold: float = 1.0, decay_factor: float = 1.0):
        self.project_root = Path(project_root)
        self.data_dir = self.project_root / "data"
        self.raw_dir = self.data_dir / "rawdata"
        self.analysis_dir = self.data_dir / "analysis"
        self.turnover_threshold = turnover_threshold
        self.decay_factor = decay_factor
        
        # Ensure directories exist
        self.analysis_dir.mkdir(parents=True, exist_ok=True)
        
    def run(self, ts_code: Optional[str] = None):
        """
        Run analysis for one or all stocks.
        """
        logging.info("Starting Survival Volume Analysis...")
        if ts_code:
            # Process single
            symbol = ts_code.split('.')[0] # Simple parsing
            self._process_single_stock(ts_code, symbol)
        else:
            # Process all in analysis_dir (since input is stock_analysis.json)
            # Find all subdirectories in analysis_dir
            if not self.analysis_dir.exists():
                logging.warning(f"Analysis directory not found: {self.analysis_dir}")
                return

            stock_dirs = [d for d in self.analysis_dir.iterdir() if d.is_dir()]
            total = len(stock_dirs)
            logging.info(f"Found {total} stocks in analysis dir to analyze.")
            
            for i, d in enumerate(stock_dirs):
                symbol = d.name
                # Skip if not a stock dir (simple check: name is digits)
                if not symbol.isdigit() and not (len(symbol) == 6):
                    continue
                    
                try:
                    self._process_single_stock(None, symbol)
                except Exception as e:
                    logging.error(f"Failed survival analysis for {symbol}: {e}")
                
                if (i+1) % 100 == 0:
                    logging.info(f"Processed {i+1}/{total} stocks.")
                    
        logging.info("Survival Volume Analysis Completed.")

    def _process_single_stock(self, ts_code: Optional[str], symbol: str):
        # Read from stock_analysis.json
        json_path = self.analysis_dir / symbol / "stock_analysis.json"
        if not json_path.exists():
            return
            
        try:
            with open(json_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
            cols = data.get("columns", [])
            rows = data.get("data", [])
            
            if not cols or not rows:
                return
                
            df = pd.DataFrame(rows, columns=cols)
            
            # Run calculation
            res = self.calculate(df)
            
            if res:
                # Save to same directory
                target_dir = self.analysis_dir / symbol
                target_dir.mkdir(parents=True, exist_ok=True)
                out_file = target_dir / "survival_volume.json"
                
                # Custom JSON dump to keep distribution items on one line
                json_str = json.dumps(res, ensure_ascii=False, indent=2)
                # Collapse [ \n  123.45, \n  678.90 \n ] -> [123.45, 678.90]
                json_str = re.sub(r'\[\s+([-\d\.]+),\s+([-\d\.]+)\s+\]', r'[\1, \2]', json_str)
                
                with open(out_file, 'w', encoding='utf-8') as f:
                    f.write(json_str)
                    
        except Exception as e:
            logging.error(f"Error processing {symbol}: {e}")

    def calculate(self, df: pd.DataFrame, price_bin_size: float = 0.01) -> Dict:
        """
        Calculate survival volume distribution.
        """
        if df.empty:
            return {}
            
        required_cols = ['trade_date', 'high', 'low', 'vol', 'turnover_rate']
        for col in required_cols:
            if col not in df.columns:
                # logging.error(f"Missing column {col} in input DataFrame")
                # turnover_rate might be missing if older analysis
                return {}

        # 1. Preprocess
        df = df.copy()
        df['trade_date'] = df['trade_date'].astype(str)
        df = df.sort_values('trade_date', ascending=True).reset_index(drop=True)
        
        # Ensure turnover_rate is float
        df['turnover_rate'] = pd.to_numeric(df['turnover_rate'], errors='coerce').fillna(0.0)
        # Convert % to ratio
        df['turnover_ratio'] = df['turnover_rate'] / 100.0 * self.decay_factor
        df['turnover_ratio'] = df['turnover_ratio'].clip(upper=1.0)
        df['retention_ratio'] = 1.0 - df['turnover_ratio']
        
        # 2. Identify Analysis Period (Backwards)
        cumulative_turnover = 0.0
        start_idx = 0
        
        for i in range(len(df) - 1, -1, -1):
            cumulative_turnover += df.loc[i, 'turnover_ratio']
            if cumulative_turnover >= self.turnover_threshold:
                start_idx = i
                break
        
        # Slice data to active period
        active_df = df.iloc[start_idx:].copy().reset_index(drop=True)
        
        if active_df.empty:
            return {}

        # 3. Calculate Survival Rate
        retention_series = active_df['retention_ratio'].values
        n = len(active_df)
        survival_rates = np.ones(n)
        current_survival = 1.0
        
        for i in range(n - 2, -1, -1):
            current_survival *= retention_series[i+1]
            survival_rates[i] = current_survival
            
        active_df['survival_rate'] = survival_rates
        active_df['surviving_vol'] = active_df['vol'] * active_df['survival_rate']
        
        # 4. Map to Price Bins
        price_dist = {}
        for _, row in active_df.iterrows():
            vol = row['surviving_vol']
            high = float(row['high'])
            low = float(row['low'])
            
            if pd.isna(high) or pd.isna(low) or vol <= 0:
                continue
                
            if high == low:
                price_key = round(high, 2)
                price_dist[price_key] = price_dist.get(price_key, 0.0) + vol
            else:
                steps = max(1, int((high - low) / price_bin_size))
                vol_per_step = vol / (steps + 1)
                current_p = low
                while current_p <= high + (price_bin_size / 10.0):
                    p_key = round(current_p, 2)
                    price_dist[p_key] = price_dist.get(p_key, 0.0) + vol_per_step
                    current_p += price_bin_size

        # 5. Format Result
        sorted_dist_items = sorted(price_dist.items(), key=lambda x: x[0])
        
        current_price = float(active_df.iloc[-1]['close'])
        total_surviving_volume = active_df['surviving_vol'].sum()
        total_original_volume = active_df['vol'].sum()
        
        overall_survival_rate = 0.0
        if total_original_volume > 0:
            overall_survival_rate = (total_surviving_volume / total_original_volume) * 100
            
        total_value = sum(p * v for p, v in sorted_dist_items)
        average_cost = 0.0
        if total_surviving_volume > 0:
            average_cost = total_value / total_surviving_volume
            
        final_distribution = []
        for price, vol in sorted_dist_items:
            final_distribution.append([round(price, 2), round(vol, 2)])
        
        start_row = active_df.iloc[0]
        def safe_round(val):
            try:
                return round(float(val), 2)
            except (ValueError, TypeError):
                return None

        result = {
            "start_date": active_df.iloc[0]['trade_date'],
            "end_date": active_df.iloc[-1]['trade_date'],
            "total_original_volume": round(total_original_volume, 2),
            "total_surviving_volume": round(total_surviving_volume, 2),
            "overall_survival_rate": round(overall_survival_rate, 2),
            "average_cost": round(average_cost, 2),
            "current_price": round(current_price, 2),
            "start_date_ma20": safe_round(start_row.get('ma_20_close')),
            "start_date_ma200": safe_round(start_row.get('ma_200_close')),
            "distribution": final_distribution 
        }
        
        return result

if __name__ == "__main__":
    import sys
    project_root = Path(__file__).resolve().parent.parent.parent
    analyzer = SurvivalVolumeAnalyzer(project_root)
    analyzer.run()
