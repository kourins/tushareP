import pandas as pd
import numpy as np
import duckdb
import json
import os
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
from joblib import Parallel, delayed

def _score_daily(trade_date, daily, m_cfg):
    """日次での IsolationForest バッチ処理（並列化対応）"""
    if len(daily) < 50:
        return None
        
    X = daily[['price_change_pct', 'volume_zscore', 'volatility']].values
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)
    
    # 並列処理内なので n_jobs=1 としてオーバーヘッドを防ぐ
    model = IsolationForest(
        contamination=m_cfg.get("contamination", 0.02), 
        random_state=m_cfg.get("random_state", 42),
        n_jobs=1 
    )
    model.fit(X_scaled)
    
    dist = model.decision_function(X_scaled)
    min_d, max_d = dist.min(), dist.max()
    
    daily_scored = daily[['ts_code', 'trade_date', 'close', 'price_change_pct']].copy()
    if max_d > min_d:
        daily_scored['anomaly_score'] = 100 * (1 - (dist - min_d) / (max_d - min_d))
    else:
        daily_scored['anomaly_score'] = 0
    return daily_scored


class Backtester:
    """
    クオンツ・バックテストエンジン (DuckDB ネイティブ爆速版)
    戦略JSONに基づき、raw.duckdbから詳細なパフォーマンス統計を作成する
    """
    def __init__(self, db_path: str, strategy_name: str):
        self.db_path = db_path
        self.strategy_name = strategy_name
        self.logger = logging.getLogger("yukizou.Backtester")
        self.strategy = self._load_strategy(strategy_name)

    def _load_strategy(self, strategy_name: str) -> Dict[str, Any]:
        config_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
            "config", "strategies", f"{strategy_name}.json"
        )
        with open(config_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def _get_connection(self):
        # メモリ制限を最適化した超高速読み込みコネクション
        con = duckdb.connect(self.db_path, read_only=True)
        con.execute("PRAGMA threads=4")
        con.execute("PRAGMA memory_limit='10GB'")
        return con

    def generate_all_signals(self, start_date: Optional[int] = None, end_date: Optional[int] = None, industries: Optional[List[str]] = None) -> pd.DataFrame:
        """指定期間の全特徴量を一括で生成し、Isolation ForestでスコアリングしたDataFrameを返す"""
        con = self._get_connection()
        try:
            self.logger.info("Initializing high-speed DuckDB feature extraction...")
            f_cfg = self.strategy.get("feature_params", {})
            v_win = f_cfg.get("vol_mean_window", 30)
            volatility_win = f_cfg.get("volatility_window", 10)
            ma_win = f_cfg.get("ma_reference_window", 200)

            filter_sql = ""
            if industries:
                ind_list = "', '".join(industries)
                filter_sql = f"AND b.industry IN ('{ind_list}')"

            start_filter_base = f"AND d.trade_date >= {start_date - 10000}" if start_date else "" 
            start_filter_main = f"AND d.trade_date >= {start_date}" if start_date else ""
            end_filter = f"AND d.trade_date <= {end_date}" if end_date else ""

            # フィルターパラメータ (min_historyだけはMLに影響するので固定処理)
            filter_cfg = self.strategy.get("filter_params", {})
            min_history = filter_cfg.get("min_history_days", 120)

            # NOTE: total_mvを取得するがここではフィルタしない(マトリックス評価用に保持)
            query = f"""
            WITH base_features AS (
                SELECT 
                    d.trade_date, d.ts_code, d.close, d.vol, (d.pct_chg / 100.0) as price_change_pct,
                    b.industry,
                    AVG(d.vol) OVER w_vol AS vol_mean,
                    STDDEV_POP(d.vol) OVER w_vol AS vol_std,
                    STDDEV_POP(d.pct_chg / 100.0) OVER w_volatility AS volatility,
                    COUNT(d.close) OVER w_ma AS history_days,
                    AVG(d.amount) OVER w_short AS avg_amount,
                    ba.total_mv
                FROM daily d
                LEFT JOIN stock_basic b ON d.ts_code = b.ts_code
                LEFT JOIN basic ba ON d.ts_code = ba.ts_code AND d.trade_date = ba.trade_date
                WHERE 1=1 {filter_sql} {start_filter_base}
                WINDOW 
                    w_ma AS (PARTITION BY d.ts_code ORDER BY d.trade_date ROWS BETWEEN {ma_win - 1} PRECEDING AND CURRENT ROW),
                    w_vol AS (PARTITION BY d.ts_code ORDER BY d.trade_date ROWS BETWEEN {v_win - 1} PRECEDING AND CURRENT ROW),
                    w_volatility AS (PARTITION BY d.ts_code ORDER BY d.trade_date ROWS BETWEEN {volatility_win - 1} PRECEDING AND CURRENT ROW),
                    w_short AS (PARTITION BY d.ts_code ORDER BY d.trade_date ROWS BETWEEN 4 PRECEDING AND CURRENT ROW)
            )
            SELECT 
                trade_date, ts_code, close, industry, price_change_pct, volatility,
                CASE WHEN vol_std > 0 THEN (vol - vol_mean) / vol_std ELSE NULL END AS volume_zscore,
                total_mv
            FROM base_features
            WHERE 1=1 
                {start_filter_main.replace('d.', '')}
                {end_filter.replace('d.', '')}
                AND volatility IS NOT NULL
                AND vol_std IS NOT NULL
                AND history_days >= {min_history}
            ORDER BY trade_date, ts_code
            """
            self.logger.info("Executing massive DuckDB query...")
            raw_df = con.execute(query).df()
            if raw_df.empty:
                return pd.DataFrame()

            raw_df = raw_df.dropna(subset=['price_change_pct', 'volume_zscore', 'volatility'])

            m_cfg = self.strategy.get("model_params", {})
            grouped = list(raw_df.groupby('trade_date'))
            total_days = len(grouped)

            self.logger.info(f"Scoring {total_days} days in parallel (n_jobs=2)...")
            results = Parallel(n_jobs=2, batch_size="auto")(
                delayed(_score_daily)(trade_date, daily, m_cfg) 
                for trade_date, daily in grouped
            )

            scored_list = [r for r in results if r is not None]
            if not scored_list:
                return pd.DataFrame()

            scored_df = pd.concat(scored_list, ignore_index=True)
            
            # _score_dailyで落とした total_mv をマージで復元
            scored_df = pd.merge(scored_df, raw_df[['trade_date', 'ts_code', 'total_mv', 'industry']], on=['trade_date', 'ts_code'], how='left')
            
            return scored_df
        finally:
            con.close()

    def evaluate_signals(self, scored_df: pd.DataFrame, matrix_cfg: Dict[str, Any]) -> Dict[str, Any]:
        """抽出済みのシグナルDataFrameに対して、条件フィルタとバックテスト評価を高速に実行する"""
        start_date = matrix_cfg.get("start_date")
        end_date = matrix_cfg.get("end_date")
        min_mv = matrix_cfg.get("min_mv", 0.0)
        max_mv = matrix_cfg.get("max_mv", float('inf'))
        is_short = matrix_cfg.get("is_short", True)
        exit_days = matrix_cfg.get("exit_days", 20)
        
        # 1. パラメータによるフィルタリング
        df = scored_df.copy()
        if start_date:
            df = df[df['trade_date'] >= start_date]
        if end_date:
            df = df[df['trade_date'] <= end_date]
            
        df = df[(df['total_mv'] >= min_mv) & (df['total_mv'] < max_mv)]
        
        # JSONからのシグナル閾値適用
        s_cfg = self.strategy.get("signal_params", {})
        b_cfg = s_cfg.get("buy_signal", {})
        
        buy_mask = (df['anomaly_score'] >= b_cfg.get("min_anomaly_score", 90)) & \
                   (df['price_change_pct'] <= b_cfg.get("max_price_change_pct", -0.03))
        
        signals = df[buy_mask].copy()
        
        if signals.empty:
            return {"error": "No signals generated for the specified criteria.", "total_trades": 0}

        # 2. 評価計算 (DuckDB ネイティブ)
        con = self._get_connection()
        try:
            eval_query = f"""
            WITH fwd_prices AS (
                SELECT 
                    s.ts_code, 
                    s.trade_date AS entry_date, 
                    s.close AS entry_price,
                    d.trade_date AS fwd_date,
                    d.close AS fwd_price,
                    ROW_NUMBER() OVER (PARTITION BY s.ts_code, s.trade_date ORDER BY d.trade_date ASC) as rn
                FROM signals s
                INNER JOIN daily d 
                  ON s.ts_code = d.ts_code 
                 AND d.trade_date > s.trade_date
            ),
            filtered_fwd AS (
                SELECT * 
                FROM fwd_prices 
                WHERE rn <= {exit_days}
            )
            SELECT 
                ts_code AS symbol,
                entry_date,
                entry_price,
                MAX(rn) as actual_exit_days,
                ARGMAX(fwd_price, rn) AS exit_price,
                MAX(fwd_price) AS high_price,
                MIN(fwd_price) AS low_price
            FROM filtered_fwd
            GROUP BY ts_code, entry_date, entry_price
            """
            
            trade_df_raw = con.execute(eval_query).df()
            if trade_df_raw.empty:
                return {"error": "No complete trades found to evaluate.", "total_trades": 0}
            
            # メトリクス計算 (Long / Short の切り替え)
            if is_short:
                trade_df_raw['return'] = (trade_df_raw['entry_price'] - trade_df_raw['exit_price']) / trade_df_raw['entry_price']
                trade_df_raw['max_adverse'] = (trade_df_raw['entry_price'] - trade_df_raw['high_price']) / trade_df_raw['entry_price']
            else:
                trade_df_raw['return'] = (trade_df_raw['exit_price'] - trade_df_raw['entry_price']) / trade_df_raw['entry_price']
                trade_df_raw['max_adverse'] = (trade_df_raw['low_price'] - trade_df_raw['entry_price']) / trade_df_raw['entry_price']
                
            trade_df_raw['is_win'] = trade_df_raw['return'] > 0
            
            trade_df = trade_df_raw
            wins = trade_df[trade_df['is_win']]
            losses = trade_df[~trade_df['is_win']]
            
            win_rate = len(wins) / len(trade_df) if len(trade_df) > 0 else 0
            avg_ret = trade_df['return'].mean()
            
            gross_profit = wins['return'].sum()
            gross_loss = abs(losses['return'].sum())
            pf = gross_profit / gross_loss if gross_loss > 0 else float('inf')
            
            max_dd = trade_df['max_adverse'].min() if not trade_df.empty else 0
            sharpe = (trade_df['return'].mean() / trade_df['return'].std()) * np.sqrt(252/exit_days) if len(trade_df) > 1 and trade_df['return'].std() > 0 else 0

            return {
                "period": f"{start_date}-{end_date}" if start_date and end_date else "All",
                "mv_range": f"{min_mv}-{max_mv}",
                "direction": "Short(順張り)" if is_short else "Long(逆張り)",
                "exit_days": exit_days,
                "strategy_name": self.strategy_name,
                "timestamp": datetime.now().isoformat(),
                "total_trades": int(len(trade_df)),
                "win_rate": round(float(win_rate * 100), 2),
                "avg_return": round(float(avg_ret * 100), 2),
                "profit_factor": round(float(pf), 2),
                "max_drawdown": round(float(max_dd * 100), 2),
                "sharpe_ratio": round(float(sharpe), 2)
            }
        finally:
            con.close()

    def run(self, start_date: Optional[int] = None, end_date: Optional[int] = None, industries: Optional[List[str]] = None) -> Dict[str, Any]:
        """互換性維持のための単一バックテスト実行ラッパー（結果をJSON書き出し）"""
        scored_df = self.generate_all_signals(start_date, end_date, industries)
        if scored_df.empty:
            return {"error": "No valid data to score."}
            
        bt_cfg = self.strategy.get("backtest_params", {})
        filter_cfg = self.strategy.get("filter_params", {})
        label = self.strategy.get("signal_params", {}).get("buy_signal", {}).get("label", "")
        
        matrix_cfg = {
            "start_date": start_date,
            "end_date": end_date,
            "min_mv": filter_cfg.get("min_total_mv", 0.0),
            "max_mv": float('inf'),
            "is_short": "売" in label or "順" in label,
            "exit_days": bt_cfg.get("exit_days", 20)
        }
        
        stats = self.evaluate_signals(scored_df, matrix_cfg)
        
        if "error" not in stats:
            stats["test_period"] = {"start": start_date, "end": end_date}
            stats["parameters"] = self.strategy
            save_dir = "/Users/kourins99/マイドライブ/tushareP/yukizou/data/backtest_results"
            os.makedirs(save_dir, exist_ok=True)
            save_path = os.path.join(save_dir, f"bt_{self.strategy_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
            with open(save_path, "w", encoding="utf-8") as fs:
                json.dump(stats, fs, indent=4, ensure_ascii=False)
                
        return stats
