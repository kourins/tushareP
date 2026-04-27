import pandas as pd
import numpy as np
import duckdb
import json
import os
import logging
from typing import Optional, Dict, Any
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

class AnomalyEngine:
    """
    AI異常検知エンジン (V字反発 / 天井警戒 シグナル抽出)
    データソース: raw.duckdb
    """
    def __init__(self, db_path: str, strategy_name: str = "anomaly_v1"):
        self.db_path = db_path
        self.logger = logging.getLogger("yukizou.AnomalyEngine")
        self.strategy = self._load_strategy(strategy_name)

    def _load_strategy(self, strategy_name: str) -> Dict[str, Any]:
        """戦略JSONファイルを読み込む"""
        config_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
            "config", "strategies", f"{strategy_name}.json"
        )
        if not os.path.exists(config_path):
            self.logger.warning(f"Strategy file not found: {config_path}. Using hardcoded defaults.")
            return {
                "feature_params": {"vol_mean_window": 30, "volatility_window": 10, "ma_reference_window": 200},
                "model_params": {"contamination": 0.02, "random_state": 42},
                "signal_params": {
                    "buy_signal": {"label": "🟢 セリクラ反発狙い (買い)", "min_anomaly_score": 90.0, "max_price_change_pct": -0.03},
                    "sell_signal": {"label": "🔴 クライマックス警戒 (売り)", "min_anomaly_score": 80.0, "min_price_change_pct": 0.0, "min_vol_zscore": 2.0}
                }
            }
        
        with open(config_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def _get_connection(self):
        return duckdb.connect(self.db_path, read_only=True)

# 重複したメソッドを削除
        
        try:
            if target_date is None:
                latest_date_df = con.execute("SELECT MAX(trade_date) as max_date FROM daily").df()
                if latest_date_df.empty or pd.isna(latest_date_df['max_date'].iloc[0]):
                    return pd.DataFrame()
                target_date = int(latest_date_df['max_date'].iloc[0])
            
            self.logger.info(f"Extracting anomalies for {target_date} using strategy {self.strategy.get('name')}...")

            feature_cfg = self.strategy.get("feature_params", {})
            # 特徴量エンジニアリングパラメータ
            vol_win = feature_cfg.get("vol_mean_window", 30)
            ma_win = feature_cfg.get("ma_reference_window", 200)
            volatility_win = feature_cfg.get("volatility_window", 10)

            # フィルターパラメータ
            filter_cfg = self.strategy.get("filter_params", {})
            min_history = filter_cfg.get("min_history_days", 120)
            min_mv = filter_cfg.get("min_total_mv", 0.0)
            min_amount = filter_cfg.get("min_avg_amount_5d", 0.0)
            
            max_window = max(ma_win, vol_win, volatility_win, 5)

            # 対象日とその直近の必要な営業日だけにあらかじめ絞り込んだ上で、
            # DuckDBの強力なWindow関数を使って一括で特徴量を計算する（超高速化）
            query = f"""
            WITH recent_dates AS (
                SELECT DISTINCT trade_date FROM daily
                WHERE trade_date <= {target_date}
                ORDER BY trade_date DESC LIMIT {max_window + 5}
            ),
            target_data AS (
                SELECT d.trade_date, d.ts_code, d.close, d.vol, d.pct_chg, d.amount
                FROM daily d
                INNER JOIN recent_dates rd ON d.trade_date = rd.trade_date
            ),
            calculated AS (
                SELECT 
                    d.trade_date, 
                    d.ts_code, 
                    d.close, 
                    d.vol,
                    (d.pct_chg / 100.0) AS price_change_pct,
                    AVG(d.vol) OVER w_vol AS vol_mean,
                    STDDEV_SAMP(d.vol) OVER w_vol AS vol_std,
                    STDDEV_SAMP(d.pct_chg / 100.0) OVER w_volatility AS volatility,
                    COUNT(d.close) OVER w_ma AS history_days,
                    AVG(d.amount) OVER w_short AS avg_amount,
                    b.total_mv
                FROM target_data d
                LEFT JOIN basic b ON d.ts_code = b.ts_code AND d.trade_date = b.trade_date
                WINDOW 
                    w_ma AS (PARTITION BY d.ts_code ORDER BY d.trade_date ROWS BETWEEN {ma_win - 1} PRECEDING AND CURRENT ROW),
                    w_vol AS (PARTITION BY d.ts_code ORDER BY d.trade_date ROWS BETWEEN {vol_win - 1} PRECEDING AND CURRENT ROW),
                    w_volatility AS (PARTITION BY d.ts_code ORDER BY d.trade_date ROWS BETWEEN {volatility_win - 1} PRECEDING AND CURRENT ROW),
                    w_short AS (PARTITION BY d.ts_code ORDER BY d.trade_date ROWS BETWEEN 4 PRECEDING AND CURRENT ROW)
            )
            SELECT 
                trade_date, ts_code, close, price_change_pct, volatility,
                CASE WHEN vol_std > 0 THEN (vol - vol_mean) / vol_std ELSE NULL END AS volume_zscore,
                total_mv, avg_amount
            FROM calculated
            WHERE trade_date = {target_date}
              AND volatility IS NOT NULL
              AND vol_std IS NOT NULL
              AND history_days >= {min_history}
              {f"AND total_mv >= {min_mv}" if min_mv > 0 else ""}
              {f"AND avg_amount >= {min_amount}" if min_amount > 0 else ""}
            """
            
            target_df = con.execute(query).df()
            if target_df.empty:
                return pd.DataFrame()

            if len(target_df) < 50:
                self.logger.warning(f"Not enough stocks for {target_date}. Rows: {len(target_df)}")
                return pd.DataFrame()

            # AI異常検知モデル
            model_cfg = self.strategy.get("model_params", {})
            features = ['price_change_pct', 'volume_zscore', 'volatility']
            X = target_df[features]
            
            scaler = StandardScaler()
            X_scaled = scaler.fit_transform(X)
            
            model = IsolationForest(
                contamination=model_cfg.get("contamination", 0.02),
                random_state=model_cfg.get("random_state", 42)
            )
            model.fit(X_scaled)
            
            dist = model.decision_function(X_scaled)
            min_dist, max_dist = dist.min(), dist.max()
            if max_dist > min_dist:
                target_df['anomaly_score'] = 100 * (1 - (dist - min_dist) / (max_dist - min_dist))
            else:
                target_df['anomaly_score'] = 0

# シグナル判定 (複数のシグナル設定を汎用的に処理)
            signal_params = self.strategy.get("signal_params", {})

            def classify_signal(row):
                score = row['anomaly_score']
                price_chg = row['price_change_pct']
                vol_z = row['volume_zscore']

                # 外部から指定されたsignal条件を適用
                if signal_min_score is not None and score < signal_min_score:
                    return "⚪️ NORMAL"
                if signal_max_price_change_pct is not None and price_chg > signal_max_price_change_pct:
                    return "⚪️ NORMAL"

                for sig_key, cfg in signal_params.items():
                    # 必須: 異常度スコアの閾値
                    if score < cfg.get("min_anomaly_score", 90):
                        continue

                    # 任意: 価格変動率 (上限)
                    if "max_price_change_pct" in cfg and price_chg > cfg["max_price_change_pct"]:
                        continue

                    # 任意: 価格変動率 (下限)
                    if "min_price_change_pct" in cfg and price_chg < cfg["min_price_change_pct"]:
                        continue

                    # 任意: 出来高Zスコア (下限)
                    if "min_vol_zscore" in cfg and vol_z < cfg["min_vol_zscore"]:
                        continue

                    # すべての条件を満たせば採用 (最初に見つかったものを返す)
                    return cfg.get("label", f"💡 {sig_key}")

                return "⚪️ NORMAL"

            target_df['signal'] = target_df.apply(classify_signal, axis=1)
            return target_df

        finally:
            con.close()
