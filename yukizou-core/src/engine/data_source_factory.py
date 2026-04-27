from typing import Any, Dict
from src.interfaces.data_source import BaseDataSource
from src.engine.data_sources import DuckDBSource


class DataSourceFactory:
    """
    データソースのファクトリクラス。
    設定ディクタルに応じて適切な BaseDataSource 実装を生成する。
    """

    _registry: Dict[str, type] = {}

    @classmethod
    def register(cls, source_type: str, source_class: type):
        """
        データソース実装をレジストリに登録する。
        例: DataSourceFactory.register("oracle", OracleSource)
        """
        if not issubclass(source_class, BaseDataSource):
            raise TypeError(f"{source_class} must be a subclass of BaseDataSource")
        cls._registry[source_type] = source_class

    @classmethod
    def create(cls, config: Dict[str, Any]) -> BaseDataSource:
        """
        設定に応じてデータソースを生成して返す。

        設定例:
            {"type": "duckdb", "db_path": "data.duckdb"}
            {"type": "csv", "csv_dir": "data/csv/"}
            {"type": "oracle", "dsn": "localhost/orcl", "user": "scott", ...}

        type が省略された場合は duckdb がデフォルト。
        """
        source_type = config.get("type", "duckdb")

        if source_type not in cls._registry:
            raise ValueError(
                f"Unknown data source type: '{source_type}'. "
                f"Registered types: {list(cls._registry.keys())}. "
                f"Register new sources via DataSourceFactory.register()"
            )

        source_class = cls._registry[source_type]
        return source_class(**{k: v for k, v in config.items() if k != "type"})


# デフォルトデータソースを登録
DataSourceFactory.register("duckdb", DuckDBSource)
