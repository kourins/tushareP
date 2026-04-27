import pandas as pd
import os
from pydantic import BaseModel
from typing import Optional
from src.interfaces.anomaly_result import REQUIRED_OUTPUT_COLUMNS


# ============================================================
# 結果データモデル
# ============================================================

class AnomalyResult(BaseModel):
    """
    異常検知結果の出力カラム定義（ドキュメント/型ヒント用）。
    実行時は DataFrame として扱われ、Pydantic バリデーションは行わない。
    """
    trade_date: int
    ts_code: str
    close: float
    price_change_pct: float
    amount_zscore: Optional[float] = None
    volatility_ratio: Optional[float] = None
    anomaly_score: float
    cluster_id: int                    # -1: NORMAL, 0以上: ANOMALY CLUSTER
    dominant_features: str             # JSON文字列 (例: '{"volume_zscore": 2.5}')
    human_label: str                   # 派生文字列 (例: 'Cluster_0 [HighVol]')
    scoring_mode: str                  # "relative" | "absolute"
    signal: str                        # 後方互換性用 (human_labelと同じ)

    class Config:
        from_attributes = True


class DetectionSummary(BaseModel):
    """実行結果のサマリー"""
    strategy_name: str
    target_date: int
    total_count: int
    signal_counts: dict
    output_path: str
    validation_error_count: int = 0


# ============================================================
# 結果永続化
# ============================================================

class ResultStore:
    def __init__(self, base_dir: str = "results"):
        self.base_dir = base_dir
        os.makedirs(base_dir, exist_ok=True)

    def save_csv(self, df: pd.DataFrame, strategy_name: str, target_date: int) -> str:
        """結果をCSVとして保存する"""
        strategy_dir = os.path.join(self.base_dir, strategy_name)
        os.makedirs(strategy_dir, exist_ok=True)

        filename = f"result_{target_date}.csv"
        path = os.path.join(strategy_dir, filename)

        df.to_csv(path, index=False, encoding='utf-8-sig')
        return path

    def get_summary(self, df: pd.DataFrame, strategy_name: str, target_date: int, path: str,
                    validation_error_count: int = 0) -> DetectionSummary:
        """実行結果のサマリーを作成する"""
        missing = [c for c in REQUIRED_OUTPUT_COLUMNS if c not in df.columns]
        if missing:
            raise ValueError(f"Missing required output columns: {missing}")

        if 'signal' in df.columns:
            signal_counts = df['signal'].value_counts().to_dict()
        else:
            signal_counts = {"<unknown>": len(df)}

        return DetectionSummary(
            strategy_name=strategy_name,
            target_date=target_date,
            total_count=len(df),
            signal_counts={str(k): int(v) for k, v in signal_counts.items()},
            output_path=path,
            validation_error_count=validation_error_count
        )
