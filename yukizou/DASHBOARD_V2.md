# yukizou Dashboard v2 - リビルドガイド

**最終更新日**: 2026-04-02

---

## 🎨 概要

yukizou ダッシュボードは、モダンなデザインシステムとコンポーネントアーキテクチャで再構築されました。

### 主な改善点

1. **デザインシステムの導入**
   - 一貫したカラーパレットとタイポグラフィ
   - ダークモードを基調とした洗練された UI
   - カスタム CSS による Streamlit の見た目を強化

2. **コンポーネントライブラリ**
   - 再利用可能な UI コンポーネント
   - チャート、カード、テーブル、レイアウト
   - 保守性と拡張性の向上

3. **インタラクティブな可視化**
   - Plotly による対話的チャート
   - 異常検知マップ、スコア分布、ヒートマップ
   - リアルタイムデータ探索

4. **新機能**
   - 🏠 Dashboard - 市場概要と KPI
   - 📈 銘柄 Explorer - 銘柄検索とフィルタリング
   - 🔬 Backtest Lab - 戦略パフォーマンス分析
   - ⚙️ Settings - LLM/戦略設定

---

## 📁 新規ファイル構成

```
yukizou/
├── app.py                        # メインエントリーポイント (刷新)
├── requirements.txt              # 依存関係 (更新)
├── src/
│   └── views/
│       ├── components/           # 新規：コンポーネントライブラリ
│       │   ├── __init__.py
│       │   ├── styles.py         # デザインシステム CSS
│       │   ├── cards.py          # KPI カード
│       │   ├── charts.py         # Plotly チャート
│       │   ├── tables.py         # 拡張テーブル
│       │   └── layouts.py        # レイアウト
│       ├── dashboard.py          # 新規：ダッシュボード
│       ├── anomaly.py            # 刷新：異常検知
│       ├── explorer.py           # 新規：銘柄 Explorer
│       ├── simulation.py         # 刷新：シミュレーション
│       ├── backtest.py           # 新規：Backtest Lab
│       └── settings.py           # 新規：設定
```

---

## 🚀 使い方

### 1. 依存関係のインストール

```bash
cd yukizou

# 仮想環境を有効化
source ../venv/bin/activate  # または source venv/bin/activate

# 依存関係をインストール
pip install -r requirements.txt
```

### 2. ダッシュボードの起動

```bash
# Streamlit アプリを起動
python -m streamlit run app.py

# アクセス: http://localhost:8501
```

### 3. Docker での実行

```bash
cd ..
docker-compose up -d yukizou
```

---

## 🎨 デザインシステム

### カラーパレット

| 色 | 値 | 用途 |
|---|---|---|
| Primary | `#00c9a7` | メインカラー、アクセント |
| Background | `#0b0f19` | 背景色 |
| Surface | `#161b28` | カード、コンテナ |
| Bullish | `#00c853` | 買いシグナル |
| Bearish | `#ff5252` | 売りシグナル |

### コンポーネント

#### カード
```python
from src.views.components.cards import render_kpi_card

render_kpi_card(
    title="AI スコア",
    value="75.3",
    delta="+5.2%",
    icon="🎯",
)
```

#### チャート
```python
from src.views.components.charts import render_anomaly_scatter

fig = render_anomaly_scatter(df, x_col="volatility", y_col="anomaly_score")
st.plotly_chart(fig, use_container_width=True)
```

#### レイアウト
```python
from src.views.components.layouts import section_header

section_header(
    title="AI 異常検知",
    subtitle="Isolation Forest による検知",
    icon="🤖",
)
```

---

## 📊 画面構成

### 1. 🏠 Dashboard

市場全体の概要を表示：
- シグナルサマリー（買い/売り/観察）
- 市場統計（平均 AI スコア、アクティブ率）
- AI 異常検知マップ（散布図）
- AI スコア分布（ヒストグラム）
- 最新シグナル一覧

### 2. 🤖 AI 異常検知

異常検知の詳細分析：
- シグナル内訳
- インタラクティブチャート（タブ形式）
  - 異常検知マップ
  - スコア分布
  - ヒートマップ
- シグナル詳細（アコーディオン）

### 3. 📈 銘柄 Explorer

銘柄検索とフィルタリング：
- 検索機能（コード/名称）
- 業種フィルタ
- シグナルフィルタ
- 銘柄詳細情報

### 4. 🧪 シミュレーション

タイムトラベルバックテスト：
- 日付選択
- AI 分析実行
- バックテスト統計との照合
- 統合推奨表示

### 5. 🔬 Backtest Lab

戦略パフォーマンス分析：
- 戦略選択
- 10 年/全期間統計
- パフォーマンス解釈
- 戦略比較テーブル

### 6. ⚙️ Settings

設定管理：
- LLM モデル設定（クラウド/ローカル）
- 戦略パラメータ編集
- アプリケーション設定

---

## 🔧 カスタマイズ

### 色のテーマ変更

`src/views/components/styles.py` の `THEME` 辞書を編集：

```python
THEME = {
    "colors": {
        "primary": "#00c9a7",  # ここを変更
        # ...
    }
}
```

### 新しいチャートの追加

`src/views/components/charts.py` に新しい関数を追加：

```python
def render_my_chart(df, **kwargs):
    fig = px.xxx(df, ...)
    fig.update_layout(template=get_plotly_template())
    return fig
```

### カスタムコンポーネントの作成

`src/views/components/` に新しいファイルを作成：

```python
# my_component.py
import streamlit as st

def render_my_component(data):
    st.markdown("...")
```

---

## 🐛 既知の問題

1. **チャート機能**: 一部開発中の機能があります
2. **AI コメント統合**: LLM 分析結果の表示は計画中
3. **モバイルレスポンシブ**: 最適化の余地あり

---

## 📝 移行ガイド

### 旧バージョンからの移行

1. **バックアップ**: 既存の `app.py` と `src/views/` をバックアップ
2. **依存関係**: `requirements.txt` を更新
3. **データ**: 既存のデータファイルはそのまま使用可能
4. **設定**: `config/strategies/` と `shared_config/` は共通

### 後方互換性

- 旧 `anomaly_view.py` → 新 `src/views/anomaly.py`
- 旧 `simulation_view.py` → 新 `src/views/simulation.py`
- 旧 `search_view.py` → 新 `src/views/explorer.py`
- 旧 `components.py` → 新 `src/views/components/`

---

## 📈 今後の予定

- [ ] AI コメント統合（LLM 分析結果の表示）
- [ ] チャート機能の拡充（価格チャート、指標表示）
- [ ] モバイルレスポンシブ対応
- [ ] リアルタイムデータ更新
- [ ] エクスポート機能（PDF、CSV）

---

## 🤝 コントリビューション

バグ報告や機能提案は Issue でお願いします。

---

## 📄 ライセンス

既存のライセンスに準拠します。
