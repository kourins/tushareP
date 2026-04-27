from pydantic import BaseModel, Field
from typing import Optional, List
import pandas as pd
from src.utils.logger import logger


# ============================================================
# 検知結果 出力モデル
# 全ストラテジーが共通で使用するバリデーション契約。
# ============================================================

class AnomalyResult(BaseModel):
    """
    異常検知結果の標準モデル。
    必須カラム: ts_code, trade_date, anomaly_score, signal
    任意カラム: human_label, cluster_id, dominant_features
    戦略固有カラムは extra="allow" で透過的に許可。
    """
    ts_code: str
    trade_date: int
    anomaly_score: float = Field(ge=0.0, le=100.0)
    signal: str
    human_label: Optional[str] = None
    cluster_id: int = -1
    dominant_features: Optional[str] = None

    class Config:
        extra = "allow"


# 基盤が要求する必須出力カラム定義
REQUIRED_OUTPUT_COLUMNS: List[str] = ['ts_code', 'trade_date', 'anomaly_score', 'signal']


class ResultValidator:
    """
    DataFrame → AnomalyResult バリデーション。
    各行をバリデーションし、失敗行は除外して警告ログを出力。
    """
    @staticmethod
    def validate(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
        """
        DataFrame の各行を AnomalyResult モデルで検証する。
        Returns:
            (検証済みDataFrame, バリデーションエラー数)
        """
        if df.empty:
            return df, 0

        # 必須カラムの存在チェック
        missing = [c for c in REQUIRED_OUTPUT_COLUMNS if c not in df.columns]
        if missing:
            raise ValueError(f"Result validation failed: missing required columns: {missing}")

        records = []
        error_count = 0

        for idx, row in df.iterrows():
            try:
                result = AnomalyResult(**row.to_dict())
                records.append(result.model_dump())
            except Exception as e:
                error_count += 1
                logger.warning(f"  [result_validator] Row validation failed (index={idx}): {e}")

        if error_count > 0:
            logger.warning(f"  [result_validator] {error_count} row(s) excluded due to validation errors")

        if not records:
            logger.error("  [result_validator] All rows failed validation. Returning empty DataFrame.")
            return pd.DataFrame(), error_count

        return pd.DataFrame(records), error_count
