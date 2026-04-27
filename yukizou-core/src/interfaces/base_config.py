from pydantic import BaseModel, Field
from typing import Optional, Dict, Tuple, List


# ============================================================
# エンジン共通 設定モデル
# 全ストラテジーが継承する基底クラス。
# エンジン基盤が参照する項目（日付範囲、データビュー等）をここで定義。
# ============================================================

class DateRangeTrain(BaseModel):
    from_date: Optional[int] = None
    to_date: Optional[int] = None


class DateRangePredict(BaseModel):
    target_date: Optional[int] = None


class DateRange(BaseModel):
    date_column: str
    train: DateRangeTrain = Field(default_factory=DateRangeTrain)
    predict: DateRangePredict = Field(default_factory=DateRangePredict)


class BaseStrategyConfig(BaseModel):
    """
    全ストラテジー共通の設定基底クラス。
    エンジン基盤（pipeline, base_detector）が参照する項目を定義。

    - name: ストラテジー名
    - pipeline_type: パイプライン種別（v1, v2, ...）
    - description: 説明（任意）
    - date_range: 日付フィルタ設定
    - data_views: モード別 View マッピング
    - validate_output: 結果バリデーション有効化（任意, default=False）
    """
    name: str
    pipeline_type: str
    description: Optional[str] = None
    date_range: DateRange
    data_views: Dict[str, str]
    validate_output: bool = True
    output_columns: List[str] = Field(default_factory=list)

    class Config:
        extra = "allow"  # 戦略固有のフィールドを許可

    # ---- 日付範囲アクセサ（内部構造を隠蔽） ----

    def get_date_column(self) -> str:
        """日付フィルタ対象カラム名を返す"""
        return self.date_range.date_column

    def get_train_date_range(self) -> Tuple[Optional[int], Optional[int]]:
        """学習用日付範囲 (from_date, to_date) を返す"""
        return self.date_range.train.from_date, self.date_range.train.to_date

    def get_predict_target_date(self) -> Optional[int]:
        """推論用対象日を返す"""
        return self.date_range.predict.target_date
