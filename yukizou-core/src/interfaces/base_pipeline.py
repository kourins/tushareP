import os
from abc import ABC, abstractmethod
from typing import Optional

class BasePipeline(ABC):
    def __init__(self, db_path: str, strategy_dir: str):
        self.db_path = db_path
        self.strategy_dir = strategy_dir

    def resolve_path(self, relative_path: str) -> str:
        """戦略ディレクトリ内のパスを絶対パスとして解決する"""
        return os.path.abspath(os.path.join(self.strategy_dir, relative_path))

    @abstractmethod
    def run(self, strategy_name: str, mode: str = "train",
            target_date: Optional[int] = None,
            start_date: Optional[int] = None,
            end_date: Optional[int] = None):
        """
        指定された戦略の抽出から推論・保存までを実行する
        """
        pass
