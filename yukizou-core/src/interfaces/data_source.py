from abc import ABC, abstractmethod
from contextlib import contextmanager
from typing import Any, Generator
import pandas as pd


class BaseDataSource(ABC):
    """
    全データソースが実装すべき契約。
    SQL テンプレートをレンダリングし、DataFrame として返す。
    """

    @abstractmethod
    def execute_sql(self, sql: str) -> pd.DataFrame:
        """
        SQL（または同等クエリ）を実行して DataFrame を返す。
        """
        pass

    @contextmanager
    @abstractmethod
    def get_connection(self) -> Generator[Any, None, None]:
        """
        生コネクションを返す（常に Read-Only）。
        書き込みが必要な処理（dbInit等）は直接接続を使用すること。
        """
        pass
