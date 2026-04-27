import os
import json
import pandas as pd
from typing import Optional
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
from src.interfaces.base_detector import BaseDetector

class StrategyDetector(BaseDetector):
    """
    市場歪み検知エンジン V3 (V1完全再現版)
    旧yukizouと同様に、IsolationForestを用いて異常判定スコアを算出し、
    合致するシグナルを付与する。
    """
    def __init__(self, config):
        super().__init__(config)
        self.rules = getattr(self.config, 'rule_params', {})
        self.model_params = getattr(self.config, 'model_params', {})
        self.features = getattr(self.config, 'features', ['price_change_pct', 'volume_zscore', 'volatility'])
        self.feature_names = self.features.copy()

    def validate(self) -> bool:
        if not self.features:
            raise ValueError("特徴量リストが空です。")
        if not self.rules:
            raise ValueError("rule_params が設定されていません。")
        return True

    def get_required_columns(self) -> Optional[list[str]]:
        base_cols = ['trade_date', 'ts_code']
        extra_cols = getattr(self.config, 'output_columns', [])
        return list(dict.fromkeys(base_cols + self.features + extra_cols))

    def fit(self, df: pd.DataFrame) -> None:
        # V1のIsolationForestは「その日の断面(クロスセクション)データ」に対して
        # 動的に学習・推論を行うため、事前の全体学習は行いません。
        pass

    def predict(self, df: pd.DataFrame) -> pd.DataFrame:
        target_df = df.copy()
        
        target_df['signal'] = "⚪️ NORMAL"
        target_df['anomaly_score'] = 0.0
        
        valid_df = target_df.dropna(subset=self.features)
        if len(valid_df) == 0:
            for c in ['trade_date', 'ts_code', 'close', 'price_change_pct', 'volatility', 'volume_zscore', 'total_mv', 'avg_amount']:
                if c not in target_df.columns:
                    target_df[c] = None
            return target_df

        # 日次単位でモデル学習＆推論を行う(V1のクロスセクション評価仕様を完全再現)
        for t_date, group in valid_df.groupby('trade_date'):
            X = group[self.features]
            scaler = StandardScaler()
            X_scaled = scaler.fit_transform(X)

            model = IsolationForest(
                contamination=self.model_params.get("contamination", 0.02),
                random_state=self.model_params.get("random_state", 42)
            )
            model.fit(X_scaled)
            dist = model.decision_function(X_scaled)
            
            min_dist, max_dist = dist.min(), dist.max()
            if max_dist > min_dist:
                scores = 100 * (1 - (dist - min_dist) / (max_dist - min_dist))
            else:
                scores = 0.0

            target_df.loc[group.index, 'anomaly_score'] = scores

        def classify_signal(row):
            score = row['anomaly_score']
            price_chg = row['price_change_pct']
            vol_z = row['volume_zscore']

            for sig_key, cfg in self.rules.items():
                min_score = getattr(cfg, 'min_anomaly_score', None)
                if min_score is not None and score < min_score:
                    continue

                max_pct = getattr(cfg, 'max_price_change_pct', None)
                if max_pct is not None and price_chg > max_pct:
                    continue

                min_pct = getattr(cfg, 'min_price_change_pct', None)
                if min_pct is not None and price_chg < min_pct:
                    continue

                min_volz = getattr(cfg, 'min_volume_zscore', None)
                if min_volz is not None and vol_z < min_volz:
                    continue

                return getattr(cfg, 'label', f"💡 {sig_key}")

            return "⚪️ NORMAL"

        target_df['signal'] = target_df.apply(classify_signal, axis=1)

        # カラム並び順をV1に完全一致させる要件
        output_cols = ['trade_date', 'ts_code', 'close', 'price_change_pct', 'volatility', 'volume_zscore', 'total_mv', 'avg_amount', 'anomaly_score', 'signal']
        for col in output_cols:
            if col not in target_df.columns:
                target_df[col] = None

        return target_df[output_cols]

    def save_model(self, filepath: str) -> None:
        dirname = os.path.dirname(filepath)
        if dirname:
            os.makedirs(dirname, exist_ok=True)
            
        model_data = {
            "model_type": "v1_isolation_forest",
            "model_params": self.model_params,
            "rules": {
                k: (v.model_dump() if hasattr(v, 'model_dump') else (v.dict() if hasattr(v, 'dict') else v))
                for k, v in self.rules.items()
            }
        }
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(model_data, f, ensure_ascii=False, indent=4)

    def load_model(self, filepath: str) -> None:
        pass
