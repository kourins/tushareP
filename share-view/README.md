# Share View — データビューアー

`shared_data/` 配下の DuckDB テーブルを SQL で参照したり、CSV ファイルを表形式で確認する Streamlit アプリです。

## 起動方法

```bash
# tushareP/venv を使う場合
cd /Users/kourins99/マイドライブ/tushareP/share-view
source ../venv/bin/activate

# 依存インストール（初回のみ）
pip install -r requirements.txt

# 起動
streamlit run app.py
```

## 機能

| ビュー | 説明 |
|--------|------|
| 🗄️ SQL Explorer | `raw.duckdb` / `analysis.duckdb` に SQL を直接実行。テーブル一覧クリックで自動補完。結果を CSV ダウンロード可能。 |
| 📂 CSV Viewer | `shared_data/analysis/` 配下の CSV を選択・表示。カラムフィルター・ダウンロード対応。 |

## ディレクトリ構成

```
share-view/
├── app.py
├── requirements.txt
├── .streamlit/
│   └── config.toml    # teal ダークテーマ
└── src/
    ├── db_client.py
    └── views/
        ├── sql_explorer.py
        └── csv_viewer.py
```
