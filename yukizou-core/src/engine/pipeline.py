import os
import json
import importlib.util
import types
import pandas as pd
from typing import Optional, Any
from src.engine.data_source_factory import DataSourceFactory
from src.engine.result_store import ResultStore
from src.utils.logger import logger
from src.interfaces.base_pipeline import BasePipeline
from src.interfaces.data_source import BaseDataSource
from src.interfaces.anomaly_result import ResultValidator

class StrategyPackage:
    """
    ストラテジーパッケージの汎用コンテナ。
    config は各ストラテジー固有のモデル（Pydantic等）が入る。
    基盤は config.name のみ参照し、それ以外はストラテジーに委譲する。
    """
    def __init__(self, config: Any, sql_path: str = "", logic_path: str = ""):
        self.config = config
        self.sql_path = sql_path
        self.logic_path = logic_path

class Pipeline(BasePipeline):
    """
    標準的な「データ抽出 -> 検知ロジック実行 -> 結果保存」のフローを提供する具象クラス。
    全ストラテジーで共通。ストラテジー固有ロジックは config/ + logic/detector.py のみ。
    """
    REQUIRED_FILES = [
        "config/config.json",
        "logic/detector.py",
    ]

    # 目的別 View のデフォルトマッピング
    # config.json に data_views がなくても動作するフォールバック
    DEFAULT_DATA_VIEWS = {
        "train": "v_features_all",
        "predict": "v_features_all"
    }

    def __init__(self, db_path: str, strategy_dir: str, raw_db_path: Optional[str] = None):
        super().__init__(db_path, strategy_dir)
        self.data_source: BaseDataSource = DataSourceFactory.create({
            "type": "duckdb",
            "db_path": db_path,
            "raw_db_path": raw_db_path
        })
        self.result_store = ResultStore(base_dir=self.resolve_path("results"))
        self.models_root = self.resolve_path("models")

    # ------------------------------------------------------------------
    # config loading
    # ------------------------------------------------------------------
    def _load_strategy_package(self, strategy_name: str) -> StrategyPackage:
        config_path = self.resolve_path("config/config.json")
        logic_path = self.resolve_path("logic/detector.py")

        for fname in self.REQUIRED_FILES:
            fpath = self.resolve_path(fname)
            if not os.path.exists(fpath):
                raise FileNotFoundError(f"必須ファイルが見つかりません: {fpath}")

        with open(config_path, "r", encoding="utf-8") as f:
            config_dict = json.load(f)
            config_dict["name"] = config_dict.get("name", strategy_name)

        # 固有の config_models.py があれば Pydantic バリデーション、なければ SimpleNamespace
        config = self._try_load_config_model(config_dict) or self._dict_to_namespace(config_dict)

        return StrategyPackage(
            config=config,
            sql_path="",
            logic_path=logic_path
        )

    def _try_load_config_model(self, config_dict: dict):
        """
        strategies/{name}/config/config_models.StrategyConfig を動的ロード。
        フォルダ名が Python 識別子として無効な場合（ハイフン含む等）は
        安全にフォールバックする。
        """
        strategy_name = os.path.basename(self.strategy_dir)

        # Python モジュール名として有効かチェック（ハイフン等を除外）
        if not strategy_name.isidentifier():
            logger.debug(f"Strategy dir '{strategy_name}' is not a valid Python identifier. "
                         f"Skipping dynamic config model load.")
            return None

        try:
            module = importlib.import_module(
                f"strategies.{strategy_name}.config.config_models"
            )
            return module.StrategyConfig(**config_dict)
        except (ModuleNotFoundError, ImportError, KeyError, AttributeError):
            return None

    def _dict_to_namespace(self, d: dict) -> types.SimpleNamespace:
        """dict を再帰的に SimpleNamespace に変換（ドットアクセス可能に）"""
        def convert(v):
            if isinstance(v, dict):
                return types.SimpleNamespace(**{k: convert(val) for k, val in v.items()})
            elif isinstance(v, list):
                return [convert(item) for item in v]
            return v
        return convert(d)

    # ------------------------------------------------------------------
    # detector loading
    # ------------------------------------------------------------------
    def _load_detector_class(self, logic_path: str):
        from src.interfaces.base_detector import BaseDetector
        spec = importlib.util.spec_from_file_location("strategy_module", logic_path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        for attr_name in dir(module):
            attr = getattr(module, attr_name)
            if (isinstance(attr, type) and
                issubclass(attr, BaseDetector) and
                attr is not BaseDetector):
                return attr
        raise ImportError(f"No BaseDetector subclass found in {logic_path}")

    # ------------------------------------------------------------------
    # main execution
    # ------------------------------------------------------------------
    def run(self, strategy_name: str, mode: str = "train",
            target_date: Optional[int] = None,
            start_date: Optional[int] = None,
            end_date: Optional[int] = None,
            model_version: Optional[int] = None):

        logger.info(f"--- Starting Pipeline: {strategy_name} [Mode: {mode}] ---")
        pkg = self._load_strategy_package(strategy_name)

        # Pipeline モードを config に注入（preprocess での日付フィルタ用）
        pkg.config._pipeline_mode = mode

        os.makedirs(self.models_root, exist_ok=True)

        # 1. Detector を先にインスタンス化
        detector_cls = self._load_detector_class(pkg.logic_path)
        detector = detector_cls(pkg.config)
        logger.info(f"Using detector: {detector.__class__.__name__}")

        # 2. Detector に抽出SQLを生成してもらう（DB側でフィルタプッシュダウン）
        data_views = getattr(pkg.config, 'data_views', self.DEFAULT_DATA_VIEWS)
        view_name = data_views.get(mode, self.DEFAULT_DATA_VIEWS.get(mode, "v_features_all"))

        # CLI引数を date_range にマージ
        self._merge_cli_dates_to_config(pkg, mode, target_date, start_date, end_date)

        sql = detector.build_extraction_sql(view_name)
        logger.info(f"  [extraction_sql] {sql[:200]}...")

        df = self.data_source.execute_sql(sql)

        if df is None or df.empty:
            logger.warning("No data extracted.")
            return None

        if not detector.validate():
            raise ValueError(f"ストラテジー {strategy_name} の前提条件検証に失敗しました。")

        model_path = self._resolve_model_path(detector, mode, model_version)

        summary = None
        if mode == "train":
            df = detector.preprocess(df)
            detector.fit(df)
            detector.save_model(model_path)
            logger.info(f"Model saved to: {model_path}")
            if hasattr(detector, 'cluster_info') and detector.cluster_info:
                logger.info("--- Learned Cluster Summary ---")
                for cid, info in detector.cluster_info.items():
                    logger.info(f"  {info['human_label']}: {info['dominant_features']}")
        elif mode == "predict":
            if not os.path.exists(model_path):
                raise FileNotFoundError(f"Trained model not found at: {model_path}")
            detector.load_model(model_path)
            df = detector.preprocess(df)
            result_df = detector.predict(df)

            # 出力バリデーション（デフォルト有効）
            validation_errors = 0
            if getattr(pkg.config, 'validate_output', True):
                logger.info("  [validate_output] Applying ResultValidator...")
                result_df, validation_errors = ResultValidator.validate(result_df)

            result_df = detector.postprocess(result_df)
            summary = self._finalize_result(result_df, strategy_name, target_date or df['trade_date'].max(), validation_errors)

        return summary

    def _merge_cli_dates_to_config(self, pkg, mode: str,
                                    target_date: Optional[int],
                                    start_date: Optional[int],
                                    end_date: Optional[int]):
        """CLI引数を config.date_range にマージする"""
        date_range = getattr(pkg.config, 'date_range', None)
        if not date_range:
            return

        if isinstance(date_range, dict):
            dr = date_range
        else:
            dr = date_range.model_dump() if hasattr(date_range, 'model_dump') else {}

        if mode == 'train':
            if start_date:
                dr.setdefault('train', {})['from_date'] = start_date
            if end_date:
                dr.setdefault('train', {})['to_date'] = end_date
        elif mode == 'predict':
            if target_date:
                dr.setdefault('predict', {})['target_date'] = target_date

        if isinstance(date_range, dict):
            pkg.config.date_range = dr
        elif hasattr(date_range, 'model_copy'):
            pkg.config.date_range = type(date_range)(**dr)

    def _resolve_model_path(self, detector, mode: str, model_version: Optional[int] = None) -> str:
        """
        モデルファイルのパスを解決する。
        - model_version 指定時: その特定のバージョン (_v{N}) を使用。
        - predict (指定なし): 存在する最も新しいバージョンを自動選択。
        - train (指定なし): 既存を避け、新しい連番を生成。
        """
        base_name = detector.get_model_filename()
        name, ext = os.path.splitext(base_name)
        model_path = os.path.join(self.models_root, base_name)

        # 1. 明示的なバージョン指定がある場合
        if model_version is not None:
            versioned_name = f"{name}_v{model_version}{ext}"
            versioned_path = os.path.join(self.models_root, versioned_name)
            if mode == 'predict' and not os.path.exists(versioned_path):
                raise FileNotFoundError(f"Specified model version NOT found: {versioned_path}")
            logger.info(f"  [model_version] Using explicit version: {versioned_name}")
            return versioned_path

        # 2. 自動解決
        if mode == 'predict':
            for v in range(999, 0, -1):
                v_path = os.path.join(self.models_root, f"{name}_v{v}{ext}")
                if os.path.exists(v_path):
                    logger.info(f"  [model_version] Auto-resolved to latest: {f'{name}_v{v}{ext}'}")
                    return v_path
            return model_path
        else:
            if not os.path.exists(model_path):
                return model_path
            v = 1
            while v < 1000:
                v_name = f"{name}_v{v}{ext}"
                v_path = os.path.join(self.models_root, v_name)
                if not os.path.exists(v_path):
                    logger.info(f"  [model_version] Saving to new version: {v_name}")
                    return v_path
                v += 1
            raise RuntimeError("Model versioning reached safe limit")

    def _finalize_result(self, result_df: pd.DataFrame, strategy_name: str, date: int,
                         validation_error_count: int = 0):
        output_path = self.result_store.save_csv(result_df, strategy_name, date)
        summary = self.result_store.get_summary(result_df, strategy_name, date, output_path, validation_error_count)
        return summary
