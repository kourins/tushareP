# market-base

**中国株式データ収集・高速分析パイプライン**

Tushare Pro API から生データを収集し、SQL (DuckDB) をフル活用して高速にデータマート (`analysis.duckdb`) を構築・同期するプロジェクトです。

---

## 🌟 プロジェクトの核心: SQL主導の解析
このプロジェクトは、複雑な Python によるループ処理ではなく、**`shared_config/view/view_config.json` で定義された SQL** によってすべての分析（移動平均、復権計算、CANSLIM 指標、財務分析など）を行います。

- **`raw.duckdb`**: Tushare から取得した全履歴の蓄積層（生データ保管庫）
- **`analysis.duckdb`**: `view_config.json` に基づき、必要な期間・銘柄だけを抽出・計算した公開層（データマート）

---

## 🚀 運用コマンド一覧

統合 CLI ツール `manage.py` を使用します。

### 1. データ収集 (Batch)
Tushare API から最新データを取得し `raw.duckdb` に蓄積します。

```bash
python manage.py batch daily          # 最新日(本日分)の株価・需給データを差分更新
python manage.py batch holders        # 大株主・機関投資家情報の更新
python manage.py batch archive        # 初回導入時: 過去10年分の株価全量履歴取得
python manage.py batch archive_fina   # 初回導入時: 過去10年分の財務全量履歴取得
```

### 2. データ変換・同期 (Analysis)
生データを加工し、`analysis.duckdb` 内に View や物理テーブルを作成します。

```bash
python manage.py analysis daily       # 下記の同期(sync)処理を一括実行
python manage.py analysis sync        # view_config.json に基づく全View/Tableの再構築
```

---

## 📂 主要な構成ファイル

- **`manage.py`**: プロジェクト全体のオーケストレーション
- **`src/batch/`**: Tushare API との通信および生データの保存
- **`src/analysis/raw_sync.py`**: `view_config.json` を読み込み、SQL を動的に発行してデータを同期
- **`shared_config/view/view_config.json`**: **分析ロジックそのもの。** ここで作成する Table/View とその SQL を定義します。

---

## 💡 開発・メンテナンス

計算ロジック（例: 移動平均の日数を変えたい、新しい指標を追加したい）を変更する場合は、Python コードを書き換えるのではなく、**`shared_config/view/view_config.json` を編集して `python manage.py analysis sync` を実行するだけ**で反映されます。
