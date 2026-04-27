# market-insight — プロジェクト定義書

**最終更新: 2026-02-27**

---

## プロジェクト概要

中国株式分析 Web ダッシュボード。
`market-base` が生成したデータマート（`analysis.duckdb`）を読み込んで可視化する Streamlit アプリです。

**設計思想：完全な分離とポータビリティ**
`market-base` (データ収集・構築) と `market-insight` (データ可視化) は完全に分離して運用可能な設計です。
`market-base` で構築された `analysis.duckdb` を、本プロジェクトの `data/` 配下に物理コピーして配置するだけで、どこでも独立してWebアプリケーションとして稼働（READ ONLY）させることができます。

---

## 技術スタック

| カテゴリ | 技術 | 用途 |
|---|---|---|
| Language | Python 3.9+ | 主要開発言語 |
| Frontend | Streamlit | Web UI |
| Charts | Plotly / LightweightCharts | チャート描画 |
| Database | DuckDB | ローカルDB（`data/analysis.duckdb` を直接参照） |

---

## ディレクトリ構成

```text
market-insight/
├── app.py                        # Streamlitエントリーポイント
├── requirements.txt              # Python依存パッケージ
├── PROJECT.md
├── README.md
├── .env                          # 環境設定
├── config/                       # 設定フォルダ
├── data/                         # 表示データフォルダ (distributionで配布)
│   ├── analysis.duckdb           # market-baseから配布される分析DB
│   └── dict/                     # 辞書ファイル
├── logs/                         # 実行ログファイル格納
├── src/                          # ソースコード
│   ├── core/                     # db_client / ai_client などのデータ取得層
│   ├── utils/                    # UIパーツ・辞書変換ツールなど
│   └── views/                    # メインとなるStreamlit描画ロジック
└── tests/                        # テストコード
```

---

## 他PJとの関係

| PJ | 関係 | データ |
|---|---|---|
| market-base | データ供給元 | 生成された `analysis.duckdb` を当PJの `data/` に配備して利用 |

---

## APIキー管理

| キー | 用途 | 保管場所 |
|---|---|---|
| Tushare Token | **不要** | — |
| Deepseek API | **不要** | — |
| Gemini API | **不要** | — |

---

## ロードマップ

| フェーズ | 内容 | 状況 |
|---|---|---|
| 📐 設計 | JSON読出構成から分析DB(DuckDB)直接参照構成へアーキテクチャ更新 | **Done** |
| 🧑‍💻 実装 | `src/data/db_client.py` などのDBアクセス層（Pandas DataFrame抽出）構築 | 未着手 |
| 📋 移行 | `src/views/` などの主要UI画面の移植・実装（Streamlit） | 未着手 |
| 📋 移行 | ポートフォリオ機能の移植（JSON読み書き） | 未着手 |
| 🚀 実行 | app.py を起動して動作検証 | 未着手 |
