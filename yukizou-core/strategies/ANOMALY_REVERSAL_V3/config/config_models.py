from pydantic import BaseModel, Field
from typing import Optional, Dict, Union
from src.interfaces.base_config import BaseStrategyConfig

class RuleParam(BaseModel):
    max_price_change_pct: Optional[float] = None
    min_price_change_pct: Optional[float] = None
    min_volume_zscore: Optional[float] = None
    min_volatility: Optional[float] = None
    min_anomaly_score: Optional[float] = None
    label: str

class StrategyConfig(BaseStrategyConfig):
    """V3(V1互換) のルールパラメータおよびMLモデルパラメータを定義"""
    features: list[str]
    model_params: Dict[str, Union[float, str, int]] = Field(default_factory=dict)
    rule_params: Dict[str, RuleParam] = Field(default_factory=dict)
