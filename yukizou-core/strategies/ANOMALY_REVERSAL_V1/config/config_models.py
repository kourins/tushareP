from pydantic import BaseModel
from src.interfaces.base_config import BaseStrategyConfig


# ============================================================
# ANOMALY_REVERSAL_V1 固有の config モデル定義
# このファイルはストラテジーが独自に管理し、基盤モジュールは関与しない。
# ============================================================

class ModelParams(BaseModel):
    contamination: float
    random_state: int
    anomaly_percentile_threshold: float
    kmeans_clusters: int
    kmeans_n_init: int


class StrategyConfig(BaseStrategyConfig):
    """V1 固有のモデルパラメータを追加"""
    pipeline_type: str
    features: list[str]
    model_params: ModelParams
