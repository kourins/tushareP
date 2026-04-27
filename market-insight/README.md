# market-insight

**中国株式分析 Web ダッシュボード**

`market-base` が構築したデータマート（`analysis.duckdb`）のデータを可視化する Streamlit ベースのアプリケーションです。
**APIキー不要・データ収集スクリプト不要・完全読み取り専用** で動作します。

---

## 運用形態（完全分離アーキテクチャ）

本アプリは、データ構築基盤である `market-base` と切り離して単独で動作するように設計されています。
運用する際は、`market-base` で定期的に生成される最新の **`analysis.duckdb` ファイルを物理コピーし、本アプリの `data/` ディレクトリ配下に配置するだけ** で最新の分析ダッシュボードとして利用可能です。

## セットアップ

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

## データの配置

`market-base` プロジェクトで生成されたデータベースファイルをコピーして配置してください。

```bash
# （例）market-base プロジェクトからコピーする場合
cp ../market-base/data/analysis.duckdb ./data/
```

## 実行

```bash
python -m streamlit run app.py
```

## アプリの主な機能（予定）

- **市場ダッシュボード**：インデックスの動向、主要指標のサマリー
- **銘柄分析ビュー**：
  - 各種テクニカル指標・移動平均線の表示（`stock`）
  - CANSLIM投資指標のダッシュボード（`canslim`）
  - 業績（財務指標・速報・予想）の推移グラフ（`fina_indicator`, `express`, `forecast`）
- **ポートフォリオ機能**：個別保有銘柄の管理機能（※このデータのみローカルのJSONに保持）
