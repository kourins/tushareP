# Yukizou Core Architecture - Class Diagram

**「基盤 (Foundation)」**と**「各ストラテジー (Strategies)」**を完全に分離した、プラグインベースのアーキテクチャ。

## クラス図 (Mermaid)

```mermaid
classDiagram
    %% ===== インターフェース (Contracts) =====
    class BaseDetector {
        <<interface>>
        +config: Any
        +fit_predict(df: pd.DataFrame) pd.DataFrame*
        +validate() bool
        +preprocess(df: pd.DataFrame) pd.DataFrame
        +postprocess(df: pd.DataFrame) pd.DataFrame
        +get_model_filename() str
        +fit(df: pd.DataFrame) void
        +predict(df: pd.DataFrame) pd.DataFrame
        +save_model(filepath: str) void
        +load_model(filepath: str) void
    }

    class BasePipeline {
        <<interface>>
        +db_path: str
        +strategy_dir: str
        +run(strategy_name, mode, target_date, start_date, end_date)*
        +resolve_path(relative_path) str
    }

    class BaseDataSource {
        <<interface>>
        +execute_sql(sql: str) pd.DataFrame*
        +get_connection() Generator[Any, None, None]*
        <<Note: get_connection() は常に Read-Only>>
    }

    class BaseStrategyConfig {
        <<Pydantic Model>>
        +name: str
        +pipeline_type: str
        +date_range: DateRange
        +data_views: Dict[str, str]
        +validate_output: bool
        +get_date_column() str
        +get_train_date_range() Tuple
        +get_predict_target_date() Optional[int]
    }

    class AnomalyResult {
        <<Pydantic Model>>
        +ts_code: str
        +trade_date: int
        +anomaly_score: float
        +signal: str
        +human_label: str
        +cluster_id: int
        +dominant_features: str
    }

    class ResultValidator {
        +validate(df: pd.DataFrame) Tuple[pd.DataFrame, int]
    }

    %% ===== エンジンコア (Engine Core) =====
    class StrategyPackage {
        +config: Any
        +sql_path: str
        +logic_path: str
    }

    class Pipeline {
        +data_source: BaseDataSource
        +result_store: ResultStore
        +models_root: str
        +DEFAULT_DATA_VIEWS: Dict[str, str]
        +run(strategy_name, mode, target_date, start_date, end_date) DetectionSummary
        -_load_strategy_package(strategy_name) StrategyPackage
        -_try_load_config_model(config_dict) StrategyConfig or None
        -_dict_to_namespace(d: dict) SimpleNamespace
        -_load_detector_class(logic_path) type
        -_extract_data(pkg, mode, target_date, start_date, end_date) pd.DataFrame
        -_resolve_model_path(detector) str
        -_finalize_result(result_df, strategy_name, date, error_count) DetectionSummary
    }

    class PipelineFactory {
        +create_for_strategy(strategy_name, db_path, strategies_root) BasePipeline
    }

    class DataSourceFactory {
        +_registry: Dict[str, type]
        +register(source_type, source_class) void
        +create(config: Dict[str, Any]) BaseDataSource
    }

    class DuckDBSource {
        +db_path: str
        +execute_sql(sql: str) pd.DataFrame
        +get_connection() Generator[duckdb.DuckDBPyConnection, None, None]
        <<Note: read_only=True 固定>>
    }

    class ResultStore {
        +base_dir: str
        +save_csv(df, strategy_name, target_date) str
        +get_summary(df, strategy_name, target_date, path, error_count) DetectionSummary
    }

    class StrategyViewManager {
        +DB_NAME: str
        +CONFIG_NAME: str
        +init_strategy_db(strategy_dir, raw_db_path) Dict
        -_sync_table(con, table_name, cfg, stats) void
        -_exec_sql_strategy(con, key, cfg, stats) void
    }

    %% ===== データモデル (Data Models) =====
    class DetectionSummary {
        <<Pydantic Model>>
        +strategy_name: str
        +target_date: int
        +total_count: int
        +signal_counts: Dict[str, int]
        +output_path: str
        +validation_error_count: int
    }

    %% ===== ストラテジー実装 (Strategy Implementations) =====
    class StrategyConfig {
        <<Pydantic Model (各ストラテジー固有)>>
        +name: str
        +data_views: Dict[str, str]
        +feature_params: FeatureParams
        +model_params: ModelParams
        +filter_params: FilterParams
    }

    class StrategyDetector {
        <<各ストラテジー固有>>
        +model: IsolationForest
        +scaler: RobustScaler
        +kmeans: MiniBatchKMeans
        +features: List[str]
        +fit(df) void
        +predict(df) pd.DataFrame
        +fit_predict(df) pd.DataFrame
        ...
    }

    %% ===== 継承関係 =====
    BasePipeline <|-- Pipeline
    BaseDetector <|-- StrategyDetector
    BaseDataSource <|-- DuckDBSource
    BaseStrategyConfig <|-- StrategyConfig

    %% ===== 依存関係 =====
    Pipeline "1" *-- "1" BaseDataSource : DataSourceFactory 経由
    Pipeline "1" *-- "1" ResultStore : contains
    Pipeline "1" *-- "1" StrategyPackage : creates
    Pipeline "1" ..> "1" BaseDetector : 動的ロード
    Pipeline "1" ..> "1" ResultValidator : 使用
    PipelineFactory ..> Pipeline : インスタンス化
    DataSourceFactory ..> BaseDataSource : 生成
    ResultStore "1" *-- "1" DetectionSummary : 生成
    StrategyViewManager ..> DuckDB : strategyDB.duckdb 初期化
```

## 実行フロー

```
main.py (dbInit / run)
  │
  ├─ dbInit コマンド
  │    └── StrategyViewManager.init_strategy_db()
  │         ├── strategyView.json をロード
  │         ├── strategyDB.duckdb を作成
  │         ├── tables → raw_db からコピー/フィルタ
  │         └── sql_strategy → View/Table 作成
  │
  └─ run コマンド
       └── PipelineFactory.create_for_strategy()
            └── Pipeline(db_path, strategy_dir)
                 ├── _load_strategy_package()
                 │    ├── config/config.json をロード
                 │    ├── config/config_models.py (BaseStrategyConfig継承)
                 │    └── StrategyPackage を返す
                 │
                 ├── _extract_data()
                 │    └── config.data_views[mode] → "SELECT * FROM {view_name}"
                 │
                 ├── detector を動的ロード (logic/detector.py)
                 ├── detector.validate()
                 ├── detector.preprocess(df)
                 │    └── BaseDetector._apply_date_filter() (アクセサ経由でフィルタ)
                 │
                 ├── detector.fit / predict(df)
                 │    └── train モード時: _resolve_model_path() でバージョニング
                 │
                 ├── predict モード時: ResultValidator.validate(result_df)
                 ├── detector.postprocess(df)
                 └── _finalize_result(error_count継承)
                      └── ResultStore.save_csv() + get_summary(error_count込)
```

## 主要コンポーネントの役割

### 1. 契約 (Interfaces)
| インターフェース | 役割 |
|-----------------|------|
| **BaseDetector** | 全検知ロジックの契約。`fit()` と `predict()` が必須。`validate()`, `preprocess()`, `postprocess()` 等のライフサイクルフックを提供 |
| **BasePipeline** | パイプライン実行の基本契約。`run()` と `resolve_path()` を定義 |
| **BaseDataSource** | データ取得先の抽象化。`execute_sql()` と `get_connection()` を提供。**`get_connection()` は常に Read-Only** |

### 2. 実行エンジン (Engine)
| クラス | 役割 |
|-------|------|
| **Pipeline** | 全ストラテジー共通の「抽出→検知→保存」フロー。`config.data_views` から View 名を取得して抽出。出力バリデーション、モデルのバージョニング機能を内包 |
| **PipelineFactory** | ストラテジー名から `Pipeline` を直接インスタンス化。動的探索不要 |
| **DataSourceFactory** | 設定に応じて適切なデータソースを生成。`register()` で拡張可能 |
| **DuckDBSource** | DuckDB 接続。**`read_only=True` 固定**。ストラテジーからの書き込みを防止 |
| **ResultStore** | CSV 保存 + サマリー生成 |
| **StrategyViewManager** | `strategyView.json` 駆動で `strategyDB.duckdb` を初期化（`dbInit` コマンドから呼び出し） |

### 3. ストラテジー実装 (Strategies)
| 要素 | 役割 |
|------|------|
| **config/config.json** | `data_views`（モード→View名マッピング）、`model_params`、`filter_params` |
| **config/config_models.py** | 固有 Pydantic モデル（任意。なければ `SimpleNamespace` にフォールバック） |
| **config/strategyView.json** | View 定義（`dbInit` で strategyDB に反映） |
| **logic/detector.py** | **唯一のストラテジー固有コード**。`BaseDetector` を継承 |

### 4. データモデル
| モデル | 役割 |
|-------|------|
| **AnomalyResult** | 異常検知結果の出力標準モデル。`ts_code`, `trade_date`, `anomaly_score`, `signal` が必須 |
| **DetectionSummary** | 実行サマリー。バリデーションエラー数を含む |

## ディレクトリ構造

```
yukizou-core/
  main.py                          ← CLI: run / dbInit
  src/
    interfaces/
      base_detector.py             ← BaseDetector
      base_pipeline.py             ← BasePipeline
      data_source.py               ← BaseDataSource
      strategy_config.py           ← Protocol 定義
    engine/
      pipeline.py                  ← Pipeline（全ストラテジー共通）
      pipeline_factory.py          ← PipelineFactory
      data_source_factory.py       ← DataSourceFactory
      data_sources/
        duckdb_source.py           ← DuckDBSource (read_only=True 固定)
      result_store.py              ← ResultStore + データモデル
    utils/
      logger.py
      strategy_view.py             ← StrategyViewManager
  strategies/
    ANOMALY_REVERSAL_V1/
      config/
        config.json                ← data_views + パラメータ
        config_models.py           ← Pydantic（任意）
        strategyView.json          ← View 定義
      logic/
        detector.py                ← 唯一の固有コード
      db/
      doc/
        readme.md
        spec.md
      models/
      results/
```

## 拡張ポイント

### 新しいデータソースの追加
1. `src/engine/data_sources/` に `XxxSource.py` を作成
2. `BaseDataSource` を継承して `execute_sql()` と `get_connection()` を実装
3. `DataSourceFactory.register("xxx", XxxSource)` で登録

### 新しいストラテジーの追加
1. `strategies/NEW_STRATEGY/` を作成
2. `config/config.json`（`data_views` 定義）+ `config/strategyView.json`（View 定義）を作成
3. `logic/detector.py`（`BaseDetector` 継承）を実装
4. `python3 main.py dbInit --strategy NEW_STRATEGY` → `python3 main.py run --strategy NEW_STRATEGY --mode train`

**`src/` の修正は一切不要。**

---
> [!NOTE]
> **最終更新**: 2026/4/11
> - Contract-First 設計を導入 (AnomalyResult / BaseStrategyConfig)
> - ResultValidator によるデータ品質保証を追加
> - モデルの自動バージョニング管理を実装
