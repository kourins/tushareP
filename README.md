# TushareP (China Market Analysis Platform)

`tushareP` は、中国の株式・金融データプラットフォーム「Tushare」からデータを取得・蓄積し、AIによる高度な分析・解釈、そして洗練されたUIによる可視化までを一貫して行うための統合プラットフォームです。

このプロジェクトは、堅牢でスケーラブルなシステムを目指し、**「事実（データ基盤）」「知能（AIエンジン）」「洞察（可視化UI）」** の3本柱（マイクロサービスアーキテクチャ）で構成されています。

---

## 🏗 アーキテクチャ構成 (3 Pillars Architecture)

プロジェクト全体は以下の3つの独立したサブプロジェクトに分割されています。
詳細は [Architecture Vision](architecture_vision.md) もあわせてご参照ください。

### 1. `market-base` (事実: Facts & Data Foundation)
*   **役割:** 市場データの収集、正規化、および基礎指標の計算を担うデータ基盤。
*   **特徴:** Tushare API等からRawデータを取得してDuckDBに蓄積し、各システムへクレンジング済みのDB（`analysis.duckdb`）を配布します。すべてのデータの源泉となる「揺るぎない事実」を管理します。

### 2. `yukizou` (雪蔵・知能: Intelligence & AI Engine)
*   **役割:** `market-base` が提供する事実データをもとに、AIや高度なアルゴリズムを用いて分析・解釈を行う頭脳コンポーネント。
*   **特徴:** 複数のLLM（DeepSeek, Gemini, ローカルOllama等）を切り替えて並列・直列実行できるパイプラインを持ち、財務データの解釈やスコアリング、サマリーなどの「知能データ」を生成します。

### 3. `market-insight` (観・洞察: UI & Visualization)
*   **役割:** ユーザーが直感的に市場を理解し、意思決定を行えるようにするためのインタラクティブなWebフロントエンド。
*   **特徴:** Streamlitベースで構築され、チャート描画（Lightweight Charts等）やAIコメントの統合表示を行い、「事実」と「知能」をユーザーに「洞察」として届けます。

---

## 📂 ディレクトリ構成 (Directory Structure)

```text
tushareP/
├── market-base/            # データ収集・バッチ基盤 (Fact)
│   ├── manage.py           # バッチ実行/配布エントリポイント
│   ├── src/                # データ取得/変換ロジック
│   ├── data/               # DuckDBの原本保存先
│   └── requirements.txt
├── yukizou/                # AIアナライザー (Intelligence)
│   ├── run.py              # AI実行エントリポイント
│   ├── src/                # プロンプト/LLMアダプタ/分析ロジック
│   ├── config/             # システムプロンプト/モデル設定など
│   └── requirements.txt
├── market-insight/         # 可視化フロントエンド (Insight)
│   ├── app.py              # Streamlit Webエントリポイント
│   ├── src/                # UIコンポーネント/ビュー
│   ├── data/               # 表示用DB(配布されたもの)
│   └── requirements.txt
├── _backup/                # 旧構成のレガシーコードアーカイブ
├── architecture_vision.md  # 3本柱の設計思想ドキュメント
└── README.md               # 本ファイル
```

---

## 🚀 使い方 (Usage)

各サブプロジェクトは独立しており、それぞれのディレクトリに移動して独自のコマンドで実行します。
依存パッケージもそれぞれのディレクトリの `requirements.txt` で管理されています。

### 1. データの収集 (market-base)
```bash
cd market-base
# 仮想環境と依存関係のインストールを行ってください
# 日次株価・財務データの収集バッチを実行
python manage.py batch daily

# 他プロジェクトへデータの配布
python manage.py distribution
```

### 2. AIによる分析 (yukizou)
```bash
cd yukizou
# 指定した銘柄をDeepSeek等で分析
python run.py 000001.SZ --models deepseek-chat

# 全銘柄をローカルLLMで分析
python run.py all
```

### 3. ダッシュボードの起動 (market-insight)
```bash
cd market-insight
# Streamlitによるダッシュボード起動
python -m streamlit run app.py
# アクセス: http://localhost:8501
```

---

## 🐳 Docker 環境での実行 (Docker Compose)

当プラットフォームは `docker-compose` によるコンテナ実行に対応しています。環境構築を簡略化したい場合は、ローカルの Python 環境の代わりに Docker を利用できます。

### 1. 初回ビルド
```bash
docker-compose build
```

### 2. データの収集と配布 (market-base)
```bash
# 日次のデータバッチ処理
docker-compose run --rm market-base batch daily

# データの配布処理
docker-compose run --rm market-base distribution
```

### 3. AIによる分析 (yukizou)
```bash
# 特定の銘柄にAI分析を実行
docker-compose run --rm yukizou 000001.SZ --models deepseek-chat
```

### 4. ダッシュボードの起動 (market-insight)
```bash
# UIサーバーをバックグラウンドで起動
docker-compose up -d market-insight

# アクセス: http://localhost:8501
# 停止: docker-compose stop market-insight
```

### 5. サーバへの自動自動配布とデプロイ
プロジェクトをリモートサーバに自動で転送し、サーバ上の Docker で稼働させることができます。
`shared_config/app_config.json` 内の `dist_targets` や `docker_deploy_target` (例: `kourins99@100.108.54.85:/path/to/tushareP`) に宛先を記述した上で、以下を実行します。
```bash
cd market-base
python manage.py deploy
```
※ Rsyncでコードを同期した後、SSH経由でサーバ側での `docker-compose build && docker-compose up -d` を自動実行します。

---

## 🛠 開発・移行ステータス

現在、モノリシックであった旧 `tushareP` から3本柱構成への移行・リファクタリングが進められています。
旧仕様の古いコードやドキュメントを利用したい場合は、ルートディレクトリの `_backup/` フォルダを参照してください。


