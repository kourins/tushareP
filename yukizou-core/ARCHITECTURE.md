# yukizou-core アーキテクチャ設計書

このファイルは、AI (`cursor`/`gemini`) および開発者が `yukizou-core` を保守・拡張するにあたって守るべきルールと全体像を定義します。

## プロジェクトの目的
`yukizou-core` は、株式市場のデータ（主にDuckDB）を入力とし、各種の投資戦略・検知タスクを実行するための堅牢な基盤・エンジンです。
従来のコードベースから「戦略ロジック（設定/SQL/モデル学習など）」と「実行エンジン（基盤/ロガer/DB接続/出力保存）」を明確に分離することを目的に作られました。

## ディレクトリと責務の分離ルール

### `src/` (エンジン・基盤コード)
- **【原則変更禁止】** AI が勝手に仕様を変えたり、新しい戦略のために`src/`以下に直接処理をハードコードすることを固く禁じます。
- 戦略が追加されても、実行エンジン（パイプライン、DB接続、永続化等）は変更せずに回るように設計されています。

### `src/interfaces/` (契約・プロトコル)
- `BaseDetector` — 全ストラテジーの検知ロジックが継承すべき抽象クラス。
- `BasePipeline` — パイプライン実行の抽象インターフェース。
- `BaseDataSource` — 全データソースが実装すべき契約（SQL 実行 + 生コネクション提供）。
- `BaseStrategyConfig` — 全ストラテジー共通の設定基底クラス（アクセサ提供）。
- `AnomalyResult` — 異常検知結果の標準出力モデル（Pydantic 契約）。
- `ResultValidator` — 出力結果の型安全性を保証するバリデータ。

### `src/utils/` (ユーティリティ)
- `logger.py` — ロギング。
- `strategy_view.py` — `strategyView.json` 駆動の `strategyDB.duckdb` 初期化（`dbInit` コマンドから呼び出し）。

### `src/engine/` (実行エンジン + 結果モデル)
- `data_source_factory.py` — 設定に応じたデータソースの生成（拡張ポイント）。
- `data_sources/` — 各データソース実装（DuckDB, CSV, JSON, Oracle 等）。
- `pipeline.py` — 共通実行フロー。設定に応じたバリデーション、モデルの自動バージョニング管理。
- `result_store.py` — CSV保存・サマリー生成・結果一元管理。

### `strategies/` (戦略の共創領域)
- ここが**AIと開発者が新しい戦略を追加するためのワークスペース**です。
- 各戦略は以下のサブフォルダ構成をとります：

| フォルダ | 内容 |
|---------|------|
| `config/` | `config.json`（設定）、`config_models.py`（固有 Pydantic モデル）、`strategyView.json`（DB初期化定義） |
| `db/` | `extractor.sql`（Jinja2 テンプレート）、`strategyDB.duckdb`（分析用DB・dbInitで作成） |
| `logic/` | `detector.py`（`BaseDetector` 継承）、`pipeline.py`（`Pipeline` 継承） |
| `doc/` | `readme.md`（背景・要件）、`spec.md`（数学的仕様） |
| `results/` | 実行結果CSV（集約） |
| `models/` | 学習済みモデルファイル（集約） |

## 全体構成

```
yukizou-core/
├── main.py                        ← run / dbInit
├── src/
│   ├── interfaces/
│   │   ├── base_detector.py       ← BaseDetector (契約)
│   │   ├── base_pipeline.py       ← BasePipeline (契約)
│   │   ├── base_config.py         ← BaseStrategyConfig (設定基底)
│   │   ├── anomaly_result.py      ← AnomalyResult & ResultValidator
│   │   ├── data_source.py         ← BaseDataSource (契約)
│   │   └── strategy_config.py     ← Protocol 定義
│   ├── engine/
│   │   ├── pipeline.py            ← 汎用Pipeline（バリデーション、バージョニング込）
│   │   ├── pipeline_factory.py    ← Pipeline を直接インスタンス化
│   │   ├── data_source_factory.py ← データソース生成（拡張ポイント）
│   │   ├── data_sources/
│   │   │   └── duckdb_source.py
│   │   └── result_store.py        ← CSV保存 + サマリー生成
│   └── utils/
│       ├── logger.py
│       └── strategy_view.py       ← dbInit 用 View 管理
└── strategies/
    └── ANOMALY_REVERSAL_V1/
        ├── config/
        │   ├── config.json        ← data_views + パラメータ
        │   ├── config_models.py   ← Pydantic（任意）
        │   └── strategyView.json  ← View 定義
        ├── logic/
        │   └── detector.py        ← 唯一の固有コード
        ├── db/
        ├── doc/
        ├── models/
        └── results/      ... (同様の構成)
```

## 関連ドキュメント

- **[architecture_diagram.md](./architecture_diagram.md)** - 詳細なクラス図と実行フロー
- **[main.py](./main.py)** - コマンドラインインターフェース（`run`, `dbInit`）
- **[requirements.txt](./requirements.txt)** - 依存パッケージ一覧

## 設計原則

1. **オープン/クローズドの原則**: 基盤コードは変更せずに、新しいストラテジーを追加可能
2. **依存性逆転の原則**: 高レベルモジュールは低レベルモジュールに依存せず、抽象に依存
3. **単一責任の原則**: 各クラス/モジュールは単一の責務を持つ
4. **インターフェース分離の原則**: クライアントは使わないインターフェースに依存しない

---
> [!NOTE]
> **更新情報**: このアーキテクチャ設計は2026/4/11時点のコードベースに基づいています。
> 詳細なクラス図と実行フローは[architecture_diagram.md](./architecture_diagram.md)を参照してください。