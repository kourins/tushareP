from typing import Protocol, Any, Optional

class StrategyConfigLike(Protocol):
    """
    全ストラテジーが共通して持つべき最小限のconfigインターフェース。
    基盤モジュールはこのプロトコルのみを参照し、具体的な中関数は関与しない。
    """
    name: str

class StrategyPackageLike(Protocol):
    """
    ストラテジーパッケージの最小インターフェース。
    """
    config: Any  # 各ストラテジー固有のConfigモデル
    sql_path: str
    logic_path: str
