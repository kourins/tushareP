# market-base — プロジェクト定義書

**最終更新: 2026-02-27**

---

## プロジェクト概要

中国株式データ収集・分析パイプライン。
Tushare Pro API から取得した市場・財務データを基に分析結果を超高速に生成し、データマート（`analysis.duckdb`）を構築します。
JSONファイルや外部ファイルシステムへの出力依存を完全に排除した、**「DuckDB主導 (Single Source of Truth)」** のアーキテクチャを採用しています。

---

## 技術スタック

| カテゴリ | 技術 | 用途 |
|---|---|---| 
| Language | Python 3.9+ | 主要開発言語 |
| Data Source | Tushare Pro API | 中国金融データベース |
| Raw Storage | DuckDB (`raw.duckdb`) | 生データ永続化（蓄積層） |
| Analysis Storage| DuckDB (`analysis.duckdb`) | 分析結果永続化（データマート・アクセス層） |
| Orchestration | `manage.py` | 統合CLI |

---

## データアーキテクチャ

すべての処理は冪等性（UPSERT）を持ち、日時計のように何度実行してもデータが重複・破損しません。

```
[Tushare API]
      ↓ src/batch/jobs.py による取得・保存
[data/raw.duckdb]           ← 生データ層 (Raw Layer)
      ↓ src/analysis/ 系のコマンドによる一括計算・結合 (ASOF / Window関数)
[data/analysis.duckdb]      ← 分析層 / データマート (Analysis Layer)
      ↓ 
[Web Frontend / AI Agents]  ← このDBファイルを直接参照して高速描画・分析
```

---

## ディレクトリ構成

```text
market-base/
├── manage.py                    # 統合CLIエントリーポイント
├── requirements.txt             # Python依存パッケージ
├── PROJECT.md
├── README.md
├── .env                         # APIキー等の環境変数
├── config/                      # 共通設定・辞書
├── data/                        # データ格納フォルダ
│   ├── raw.duckdb               # 生データ層DB
│   └── analysis.duckdb          # 分析層 / データマートDB
├── logs/                        # 実行ログファイル格納
├── src/                         # ソースコード
│   ├── core/                    # 共通クライアント
│   ├── utils/                   # 各種ユーティリティ・変換
│   ├── batch/                   # APIからのデータ収集ジョブ群
│   └── analysis/                # 指標計算ジョブ群
└── tests/                       # テストコード
```

---

## ロードマップ状況

| フェーズ | 内容 | 状況 |
|---|---|---|
| 完了 | JSON出力等の依存ファイルを全て削除・撤廃 | **Done** |
| 完了 | `raw.duckdb` での生データ蓄積バッチの構築 | **Done** |
| 完了 | ASOF JOIN を用いた数千万件規模の `analysis.duckdb` 高速構築エンジンの導入 | **Done** |
| 完了 | `stock`, `canslim`, `fina`, `forecast`, `express` などすべてのテーブル更新ロジックの実装 | **Done** |
| 追加 | Webコンポーネント (Next.js 等) や AI基盤による `analysis.duckdb` を用いたUI実装 | 未着手 (Next Step) |
