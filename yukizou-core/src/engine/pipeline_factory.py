import os
from typing import Optional
from src.interfaces.base_pipeline import BasePipeline
from src.engine.pipeline import Pipeline

class PipelineFactory:
    @staticmethod
    def create_for_strategy(strategy_name: str, db_path: str, raw_db_path: Optional[str] = None, strategies_root: str = "strategies") -> BasePipeline:
        strategy_dir = os.path.join(strategies_root, strategy_name)
        if not os.path.isdir(strategy_dir):
            raise ValueError(f"Strategy directory not found: {strategy_dir}")

        # 必須ファイルの存在チェック
        for fname in Pipeline.REQUIRED_FILES:
            fpath = os.path.join(strategy_dir, fname)
            if not os.path.exists(fpath):
                raise FileNotFoundError(f"必須ファイルが見つかりません: {fpath}")

        return Pipeline(db_path, strategy_dir, raw_db_path=raw_db_path)
