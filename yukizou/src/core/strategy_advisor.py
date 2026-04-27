import pandas as pd
import numpy as np
from pathlib import Path

class StrategyAdvisor:
    """
    バックテスト統計データ(10年/全期間)と現在のシグナルを照合し、
    セクター・時価総額別の最適戦略を提案するアドバイザー・エンジン。
    """
    
    def __init__(self, data_dir: Path):
        self.data_dir = data_dir
        self.results_10y = self._load_csv("matrix_results_server_768p_10年間.csv")
        self.results_full = self._load_csv("matrix_results_server_768p_全期間.csv")

    def _load_csv(self, filename: str) -> pd.DataFrame:
        path = self.data_dir / filename
        if not path.exists():
            print(f"Warning: {path} not found.")
            return pd.DataFrame()
        return pd.read_csv(path)

    def get_market_cap_category(self, total_mv: float) -> str:
        """万元単位の時価総額をマトリックスのカテゴリ名に変換"""
        if total_mv >= 10000000:
            return "1000億元以上"
        elif total_mv >= 1000000:
            return "100億~999億元"
        elif total_mv >= 100000:
            return "10億~99億元"
        else:
            # 10億元未満は個別カテゴリがないため「全部」枠を参照
            return "全部(10億RMB~)"

    def get_recommendation(self, industry: str, total_mv: float, signal_label: str):
        """
        特定の銘柄属性に基づき、バックテスト結果から最適な戦略詳細を取得する
        """
        mc_cat = self.get_market_cap_category(total_mv)
        
        # 戦略タイプのマッピング (シグナルラベルの絵文字から判定)
        # 🟢 = 逆張り買い(Long)
        # 🔴 = 順張り売り(Short)
        if "🟢" in signal_label:
            strat_type = "逆張り買い(Long)"
        elif "🔴" in signal_label:
            strat_type = "順張り売り(Short)"
        else:
            return None

        # 10年統計の取得
        stats_10y = self._find_best_match(self.results_10y, industry, mc_cat, strat_type)
        # 全期間統計の取得
        stats_full = self._find_best_match(self.results_full, industry, mc_cat, strat_type)

        return {
            "market_cap_cat": mc_cat,
            "strategy_type": strat_type,
            "10y": stats_10y,
            "full": stats_full
        }

    def _find_best_match(self, df: pd.DataFrame, industry: str, mc_cat: str, strat_type: str):
        if df.empty:
            return None
            
        # 業界名と時価総額、戦略でフィルタ
        match = df[
            (df['業種'] == industry) & 
            (df['時価総額'] == mc_cat) & 
            (df['戦略'] == strat_type)
        ]
        
        # 業界単体で見つからない場合は「全部」セクターで補完
        if match.empty:
            match = df[
                (df['業種'] == "全部") & 
                (df['時価総額'] == mc_cat) & 
                (df['戦略'] == strat_type)
            ]

        if match.empty:
            return None

        # PFが最大のものを推奨期間とする
        # PFを数値化 (inf は 極大値として扱う)
        def parse_pf(val):
            try:
                if str(val).lower() == 'inf': return 999.0
                return float(val)
            except:
                return 0.0

        match = match.copy()
        match['pf_numeric'] = match['PF'].apply(parse_pf)
        best_row = match.sort_values(by='pf_numeric', ascending=False).iloc[0]
        
        return {
            "period": f"{best_row['保留期間']}日",
            "pf": best_row['PF'],
            "win_rate": best_row['勝率(%)'],
            "avg_ret": best_row['平均リターン(%)'],
            "count": best_row['総取引数'],
            "max_dd": best_row['最大DD(%)'],
            "sharpe": best_row['シャープレシオ'],
        }
