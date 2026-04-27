from abc import ABC, abstractmethod
from typing import Any, Optional
import pandas as pd
from src.utils.logger import logger

class BaseDetector(ABC):
    """
    すべてのストラテジー検知ロジックが継承すべき抽象クラス。
    config は各ストラテジー固有のモデル（Pydantic等）を受け取る。
    基盤は config の中関数には関与しない。
    """
    def __init__(self, config: Any):
        self.config = config

    # ---- 必須実装 ----

    @abstractmethod
    def predict(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        学習済みモデルで検知・予測を実行。入力DFに結果カラムを追加して返す。
        追加されるカラムの構成はストラテジー固有の仕様（config/doc）に準拠する。
        """
        pass

    # ---- ライフサイクルフック（任意実装） ----

    def validate(self) -> bool:
        """
        ストラテジーの自己検証。実行前の前提条件をチェックする。
        デフォルトは常にTrue。必要に応じてオーバーライド。
        """
        return True

    def get_required_columns(self) -> Optional[list[str]]:
        """
        [Pillar 2: メモリ最適化]
        抽出対象となるカラムのリストを返すフック。サブクラスでオーバーライドすること。
        デフォルトは None（全カラム抽出）。
        """
        return None

    def preprocess(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        検知前処理フック。生特徴量DFを受け取り、加工して返す。
        date_range に基づく日付フィルタを自動的に適用する。
        """
        df = df.copy()
        df = self._apply_date_filter(df)
        return df

    def _apply_date_filter(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        config.date_range に基づき日付フィルタを適用する。
        アクセサメソッドを使用して内部構造を隠蔽。
        SQL抽出後の保険として残すが、build_extraction_sql でDB側で絞り込み済みのため
        ここでは念のための検証のみ行う。
        """
        date_range = getattr(self.config, 'date_range', None)
        if not date_range:
            raise ValueError("config.date_range が定義されていません")

        # Pydantic モデルのアクセサを試行
        if hasattr(self.config, 'get_date_column'):
            date_column = self.config.get_date_column()
        elif isinstance(date_range, dict):
            date_column = date_range.get('date_column')
        else:
            date_column = getattr(date_range, 'date_column', None)

        if not date_column:
            raise ValueError("config.date_range.date_column が定義されていません")

        if df.empty or date_column not in df.columns:
            return df

        # Pipeline から注入されたモードを取得
        mode = getattr(self.config, '_pipeline_mode', None)

        if mode == 'train':
            # アクセサ経由（Pydantic）または直接取得（dict fallback）
            if hasattr(self.config, 'get_train_date_range'):
                from_date, to_date = self.config.get_train_date_range()
            elif isinstance(date_range, dict):
                train = date_range.get('train', {})
                from_date = train.get('from_date') if isinstance(train, dict) else getattr(train, 'from_date', None)
                to_date = train.get('to_date') if isinstance(train, dict) else getattr(train, 'to_date', None)
            else:
                from_date = getattr(date_range.train, 'from_date', None)
                to_date = getattr(date_range.train, 'to_date', None)

            if from_date:
                df = df[df[date_column] >= from_date]
                logger.info(f"  [date_filter] {date_column} >= {from_date} applied (post-check)")
            if to_date:
                df = df[df[date_column] <= to_date]
                logger.info(f"  [date_filter] {date_column} <= {to_date} applied (post-check)")

        elif mode == 'predict':
            if hasattr(self.config, 'get_predict_target_date'):
                target_date = self.config.get_predict_target_date()
            elif isinstance(date_range, dict):
                predict = date_range.get('predict', {})
                target_date = predict.get('target_date') if isinstance(predict, dict) else getattr(predict, 'target_date', None)
            else:
                target_date = getattr(date_range.predict, 'target_date', None)

            if target_date:
                df = df[df[date_column] == target_date]
                logger.info(f"  [date_filter] {date_column} == {target_date} applied (post-check)")

        return df

    def build_extraction_sql(self, base_view: str) -> str:
        """
        Pipelineがデータを抽出する際に使用するSQLを生成するフック。
        デフォルトでは config.date_range に基づく WHERE 句を自動付与して返す。
        戦略ごとに独自の絞り込みが必要な場合は、子クラスでオーバーライド可能。

        Args:
            base_view: 抽出元のView/Table名

        Returns:
            抽出用SQL文字列
        """
        date_range = getattr(self.config, 'date_range', None)
        if not date_range:
            raise ValueError("config.date_range が定義されていません")

        # date_column の取得
        if hasattr(self.config, 'get_date_column'):
            date_column = self.config.get_date_column()
        elif isinstance(date_range, dict):
            date_column = date_range.get('date_column')
        else:
            date_column = getattr(date_range, 'date_column', None)

        if not date_column:
            raise ValueError("config.date_range.date_column が定義されていません")

        # モードの取得
        mode = getattr(self.config, '_pipeline_mode', None)
        conditions = []

        if mode == 'train':
            if hasattr(self.config, 'get_train_date_range'):
                from_date, to_date = self.config.get_train_date_range()
            elif isinstance(date_range, dict):
                train = date_range.get('train', {})
                from_date = train.get('from_date') if isinstance(train, dict) else getattr(train, 'from_date', None)
                to_date = train.get('to_date') if isinstance(train, dict) else getattr(train, 'to_date', None)
            else:
                from_date = getattr(date_range.train, 'from_date', None)
                to_date = getattr(date_range.train, 'to_date', None)

            if from_date:
                conditions.append(f"{date_column} >= {from_date}")
                logger.info(f"  [sql_filter] WHERE {date_column} >= {from_date}")
            if to_date:
                conditions.append(f"{date_column} <= {to_date}")
                logger.info(f"  [sql_filter] WHERE {date_column} <= {to_date}")

        elif mode == 'predict':
            if hasattr(self.config, 'get_predict_target_date'):
                target_date = self.config.get_predict_target_date()
            elif isinstance(date_range, dict):
                predict = date_range.get('predict', {})
                target_date = predict.get('target_date') if isinstance(predict, dict) else getattr(predict, 'target_date', None)
            else:
                target_date = getattr(date_range.predict, 'target_date', None)

            if target_date:
                conditions.append(f"{date_column} = {target_date}")
                logger.info(f"  [sql_filter] WHERE {date_column} = {target_date}")

        req_cols = self.get_required_columns()
        if req_cols:
            # カラム名の前後にカンマやスペースが混入していても除去する (堅牢化)
            cleaned_cols = [c.strip(', ') for c in req_cols if c and c.strip(', ')]
            col_str = ", ".join(cleaned_cols)
        else:
            col_str = "*"

        # SQL 構築
        sql = f"SELECT {col_str} FROM {base_view}"
        if conditions:
            sql += " WHERE " + " AND ".join(conditions)

        return sql

    def postprocess(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        検知後処理フック。スコア付与済みDFを受け取り、最終加工して返す。
        デフォルトは素通り。
        """
        return df

    def get_model_filename(self) -> str:
        """
        カスタムモデルファイル名。デフォルト: {strategy_name}.model
        """
        return f"{self.config.name}.model"

    # ---- モデル永続化（任意実装） ----

    def fit(self, df: pd.DataFrame) -> None:
        """【任意】モデルの学習のみを行う"""
        pass

    def save_model(self, filepath: str) -> None:
        """【任意】学習済みモデルをディスクに保存する"""
        pass

    def load_model(self, filepath: str) -> None:
        """【任意】ディスクから学習済みモデルを読み込む"""
        pass
