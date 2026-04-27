# yukizou 機械学習・バックテスト機能ドキュメント

**最終更新日**: 2026-04-03

---

## 📊 概要

yukizou は、中国株式市場向けの **AI 駆動分析プラットフォーム** です。以下の 3 つのコア機能を提供します：

1. **AI 財務分析** - LLM による財務データ解釈とスコアリング
2. **AI 異常検知** - Isolation Forest によるシグナル抽出
3. **マトリックスバックテスト** - 複数条件での戦略評価

---

## 🏗 アーキテクチャ

```
yukizou/
├── run.py                          # AI 財務分析 CLI エントリーポイント
├── src/
│   ├── ai/                         # AI 分析ワークフロー
│   │   ├── ai_analyzer.py          #  LLM バッチ処理エンジン
│   │   └── ai_summary_aggregator.py # サマリー/ランキング生成
│   ├── core/                       # コアエンジン
│   │   ├── anomaly_engine.py       # 異常検知エンジン (Isolation Forest)
│   │   ├── backtester.py           # バックテストエンジン
│   │   ├── strategy_advisor.py     # 戦略アドバイザー (統計照合)
│   │   ├── data_adapter.py         # DuckDB データアダプター
│   │   ├── base_ai_client.py       # AI クライアント基底クラス
│   │   ├── deepseek_client.py      # DeepSeek API クライアント
│   │   ├── gemini_client.py        # Gemini API クライアント
│   │   └── ollama_client.py        # Ollama ローカル LLM クライアント
│   └── analysis/                   # 分析ユーティリティ
│       ├── fast_analyzer.py
│       ├── fcanslim_analyzer.py
│       └── merge_results.py
├── scripts/                        # バックテストスクリプト
│   ├── anomaly_backtest.py         # 10 年間異常検知バックテスト
│   └── matrix_backtest.py          # マトリックスバックテスト (48 パターン)
├── config/
│   └── strategies/
│       └── anomaly_v1.json         # 異常検知戦略設定
└── data/
    └── backtest_results/           # バックテスト結果保存先
```

---

## 1️⃣ AI 財務分析エンジン

### 概要

DuckDB から財務データを取得し、複数の LLM モデルで分析・スコアリング・JSON 保存します。

### 主要ファイル

- **`run.py`** - CLI エントリーポイント
- **`src/ai/ai_analyzer.py`** - AIAnalyzer クラス
- **`src/ai/ai_summary_aggregator.py`** - AISummaryAggregator クラス
- **`src/core/data_adapter.py`** - DataAdapter クラス
- **`src/core/base_ai_client.py`** - BaseAIClient 抽象クラス
- **`src/core/deepseek_client.py`** - DeepSeek API クライアント
- **`src/core/gemini_client.py`** - Gemini API クライアント
- **`src/core/ollama_client.py`** - Ollama ローカル LLM クライアント

### 処理フロー

```
1. run.py 実行
   ↓
2. AIAnalyzer 初期化
   - DuckDB (analysis.duckdb) 接続
   - LLM モデル設定読み込み (llm_models.yaml)
   - システムプロンプト読み込み (financial_analysis.md)
   ↓
3. DataAdapter.get_financial_data(ts_code)
   - fina_indicator テーブルから最新財務指標を取得
   - 主要指標: ROE, ROA, 利益率, 負債比率, 成長率等
   ↓
4. LLM クライアントで分析リクエスト
   - DeepSeek / Gemini / Ollama
   - JSON 形式で出力を要求
   ↓
5. 結果を shared_data/analysis/{ts_code}/ai_{model_id}_financial_analysis.json に保存
   ↓
6. (オプション) AISummaryAggregator で全銘柄のサマリー生成
```

### CLI 使用方法

```bash
# 特定銘柄を分析
python run.py 600519.SH

# 複数銘柄
python run.py 600519.SH 601899.SH

# 全銘柄 (ローカル LLM で直列)
python run.py all

# 全銘柄を 3 並列 (クラウド API 向け)
python run.py all --workers 3

# 先頭 100 銘柄のみ
python run.py all --limit 100

# 500 番目から 100 銘柄
python run.py all --offset 500 --limit 100

# モデル指定
python run.py all --models qwen2.5-7b

# 強制再分析
python run.py all --force

# サマリー/ランキング生成
python run.py summary

# 利用可能モデルを表示
python run.py --list-models
```

### 出力データ構造

```json
{
  "ts_code": "600519.SH",
  "name": "貴州茅台",
  "updated_date": "2025-12-31",
  "Score": [8, 7, 9, 6, 8, 5],
  "Profitability": 8,
  "Efficiency": 7,
  "Solvency": 9,
  "Growth": 6,
  "PerShare_CF": 8,
  "Forecast": 5,
  "analysis_summary": "財務体質は極めて健全...",
  "Score_comment": "..."
}
```

### LLM モデル設定

**`shared_config/llm_models.yaml`**:

```yaml
cloud_models:
  - id: deepseek-chat
    provider: deepseek
    enabled: false

  - id: gemini-pro
    provider: gemini
    enabled: false

local_models:
  - id: qwen2.5-7b
    provider: ollama
    api_url: "http://100.108.54.85:11434"
    model_name: "qwen2.5:7b"
    enabled: true
```

---

## 2️⃣ AI 異常検知エンジン (Isolation Forest)

### 概要

`raw.duckdb` の全履歴データを活用し、Isolation Forest で「セリクラ反発」と「天井圏」を自動検知します。

### 主要ファイル

- **`src/core/anomaly_engine.py`** - AnomalyEngine クラス
- **`config/strategies/anomaly_v1.json`** - 戦略設定ファイル

### 処理フロー

```
1. AnomalyEngine 初期化
   - raw.duckdb 接続
   - 戦略 JSON 読み込み (anomaly_v1.json)
   ↓
2. DuckDB で特徴量エンジニアリング
   - 価格変動率 (price_change_pct)
   - 出来高 Z スコア (volume_zscore)
   - ボラティリティ (volatility_10d)
   ↓
3. Isolation Forest で異常スコア計算
   - StandardScaler で標準化
   - 異常度スコアを 0-100 に正規化
   ↓
4. シグナル分類
   - 🟢 セリクラ反発狙い (買い): スコア ≥ 90 かつ 価格変動 < -3%
   - 🔴 クライマックス警戒 (売り): スコア ≥ 80 かつ 価格変動 > 0 かつ 出来高 Z > 2.0
   - ⚪️ NORMAL: 上記以外
   ↓
5. 結果 DataFrame を返す
```

### 特徴量設定

```json
{
  "feature_params": {
    "vol_mean_window": 30,
    "volatility_window": 10,
    "ma_reference_window": 200
  },
  "filter_params": {
    "min_history_days": 120,
    "min_total_mv": 0.0,
    "min_avg_amount_5d": 0.0
  },
  "model_params": {
    "contamination": 0.02,
    "random_state": 42
  },
  "signal_params": {
    "buy_signal": {
      "label": "🟢 セリクラ反発狙い (買い)",
      "min_anomaly_score": 90.0,
      "max_price_change_pct": -0.03
    },
    "sell_signal": {
      "label": "🔴 クライマックス警戒 (売り)",
      "min_anomaly_score": 80.0,
      "min_price_change_pct": 0.0,
      "min_vol_zscore": 2.0
    }
  }
}
```

### 使用方法

```python
from src.core.anomaly_engine import AnomalyEngine

# エンジン初期化
engine = AnomalyEngine("shared_data/raw.duckdb", strategy_name="anomaly_v1")

# 最新日の異常検知実行
df = engine.fetch_latest_anomalies()

# 特定日の異常検知実行
df = engine.fetch_latest_anomalies(target_date=20260402)

# 結果例
#   trade_date  | ts_code   | anomaly_score | signal                  | price_change_pct | volume_zscore | volatility
#   ------------|-----------|---------------|-------------------------|------------------|---------------|------------
#   20260402    | 600519.SH | 92.5          | 🟢 セリクラ反発狙い (買い) | -0.045           | -1.2          | 0.0234
```

---

## 3️⃣ バックテストエンジン

### 概要

戦略 JSON に基づき、`raw.duckdb` から詳細なパフォーマンス統計を作成します。

### 主要ファイル

- **`src/core/backtester.py`** - Backtester クラス
- **`src/core/strategy_advisor.py`** - StrategyAdvisor クラス
- **`scripts/anomaly_backtest.py`** - 10 年間異常検知バックテスト
- **`scripts/matrix_backtest.py`** - マトリックスバックテスト (48 パターン)

### 3.1 Backtester クラス

#### 処理フロー

```
1. Backtester 初期化
   - raw.duckdb 接続
   - 戦略 JSON 読み込み
   ↓
2. generate_all_signals() - 全特徴量を一括生成
   - DuckDB で Window 関数により特徴量計算
   - 日次で Isolation Forest スコアリング (並列処理 n_jobs=2)
   - スコア付き DataFrame を返す
   ↓
3. evaluate_signals() - シグナル評価
   - 条件フィルタ (時価総額、期間、業種)
   - 将来リターン計算 (DuckDB ネイティブ)
   - メトリクス計算
     - 勝率
     - 平均リターン
     - プロフィットファクター (PF)
     - 最大ドローダウン
     - シャープレシオ
   ↓
4. 結果を JSON/CSV で保存
```

#### 使用方法

```python
from src.core.backtester import Backtester

# バックテスター初期化
bt = Backtester("shared_data/raw.duckdb", strategy_name="anomaly_v1")

# 全期間のシグナル生成
scored_df = bt.generate_all_signals(
    start_date=20160101,
    end_date=20260402
)

# シグナル評価
matrix_cfg = {
    "start_date": 20160101,
    "end_date": 20260402,
    "min_mv": 100000.0,  # 10 億元
    "max_mv": float('inf'),
    "is_short": False,  # Long (逆張り買い)
    "exit_days": 20
}

stats = bt.evaluate_signals(scored_df, matrix_cfg)

# 結果例
# {
#   "period": "20160101-20260402",
#   "mv_range": "100000.0-inf",
#   "direction": "Long(逆張り)",
#   "exit_days": 20,
#   "total_trades": 1234,
#   "win_rate": 65.32,
#   "avg_return": 2.45,
#   "profit_factor": 1.87,
#   "max_drawdown": -12.34,
#   "sharpe_ratio": 1.23
# }
```

### 3.2 StrategyAdvisor クラス

#### 概要

バックテスト統計データ (10 年/全期間) と現在のシグナルを照合し、セクター・時価総額別の最適戦略を提案します。

#### 使用方法

```python
from src.core.strategy_advisor import StrategyAdvisor
from pathlib import Path

# アドバイザー初期化
advisor = StrategyAdvisor(Path("yukizou/data/backtest_results"))

# 推奨戦略取得
rec = advisor.get_recommendation(
    industry="半导体",
    total_mv=5000000.0,  # 50 億元
    signal_label="🟢 セリクラ反発狙い (買い)"
)

# 結果例
# {
#   "market_cap_cat": "100 億~999 億元",
#   "strategy_type": "逆張り買い (Long)",
#   "10y": {
#     "period": "20 日",
#     "pf": "1.87",
#     "win_rate": 65.32,
#     "avg_ret": 2.45,
#     "count": 1234,
#     "max_dd": -12.34,
#     "sharpe": 1.23
#   },
#   "full": { ... }
# }
```

### 3.3 バックテストスクリプト

#### `anomaly_backtest.py` - 10 年間異常検知バックテスト

```bash
# 実行
python scripts/anomaly_backtest.py

# 出力
# - logs/anomaly_backtest_{date}.csv
# - ターミナルにシグナル別サマリー表示
```

**処理内容:**
- 10 年間 (2500 営業日) の全履歴データを取得
- 日次で Isolation Forest スコアリング
- シグナル分類 (買い/売り/観察)
- 5 日/20 日先リターンで勝率・期待リターン計算

#### `matrix_backtest.py` - マトリックスバックテスト

```bash
# 実行
python scripts/matrix_backtest.py

# 出力
# - data/backtest_results/matrix_results_{timestamp}.csv
# - logs/matrix_results_{timestamp}.csv
```

**処理内容:**
- 全期間の AI 特徴量生成 (時間がかかる)
- 48 パターンの条件で評価
  - 時価総額: 4 カテゴリ
  - 戦略: 順張り売り/逆張り買い
  - 業種: 32 カテゴリ
  - 保留期間: 5/10/20 日
- PF 上位 20 パターンを表示
- CSV で全結果を保存

---

## 📈 評価メトリクス

### バックテスト統計指標

| メトリクス | 説明 | 計算方法 |
|---|---|---|
| **勝率** | 勝ちトレードの割合 | `wins / total_trades * 100` |
| **平均リターン** | 1 トレードあたりの平均リターン | `mean(returns) * 100` |
| **PF (Profit Factor)** | 総利益 / 総損失 | `gross_profit / gross_loss` |
| **最大 DD** | 最大ドローダウン | `min(max_adverse) * 100` |
| **シャープレシオ** | リスク調整後リターン | `(mean / std) * sqrt(252 / exit_days)` |

### シグナル分類基準

| シグナル | 条件 | 解釈 |
|---|---|---|
| 🟢 買い | スコア ≥ 90 かつ 価格変動 < -3% | 逆張り反発期待 |
| 🔴 売り | スコア ≥ 80 かつ 価格変動 > 0 かつ 出来高 Z > 2.0 | 天井圏警戒 |
| ⚪️ 観察 | 上記以外 | ノイズ/保留 |

---

## 🔧 データソース

### 使用データベース

| データベース | 用途 | 主要テーブル |
|---|---|---|
| **raw.duckdb** | 生データ (異常検知・バックテスト) | daily, basic, stock_basic |
| **analysis.duckdb** | 財務データ (AI 分析) | fina_indicator |

### 特徴量計算

```sql
-- DuckDB Window 関数による特徴量計算
SELECT
    trade_date,
    ts_code,
    close,
    vol,
    (pct_chg / 100.0) AS price_change_pct,
    AVG(vol) OVER w_vol AS vol_mean,
    STDDEV_POP(vol) OVER w_vol AS vol_std,
    STDDEV_POP(pct_chg / 100.0) OVER w_volatility AS volatility,
    COUNT(close) OVER w_ma AS history_days
FROM daily
WINDOW
    w_ma AS (PARTITION BY ts_code ORDER BY trade_date ROWS BETWEEN 199 PRECEDING AND CURRENT ROW),
    w_vol AS (PARTITION BY ts_code ORDER BY trade_date ROWS BETWEEN 29 PRECEDING AND CURRENT ROW),
    w_volatility AS (PARTITION BY ts_code ORDER BY trade_date ROWS BETWEEN 9 PRECEDING AND CURRENT ROW)
```

---

## 🚀 実行例

### 1. AI 財務分析 (全銘柄)

```bash
cd yukizou
source ../venv/bin/activate

# 全銘柄を分析 (ローカル LLM)
python run.py all

# 進捗表示例
# 14:23:45 INFO [yukizou.ai_analyzer] ============================================================
# 14:23:45 INFO [yukizou.ai_analyzer]   モデル [qwen2.5-7b] で 5000 銘柄を処理開始
# 14:23:45 INFO [yukizou.ai_analyzer]   並列ワーカー数: 1
# 14:23:45 INFO [yukizou.ai_analyzer]   強制再分析:     False
# 14:23:45 INFO [yukizou.ai_analyzer] ============================================================
# 14:24:12 INFO [yukizou.ai_analyzer] [10/5000] 0.2% | ✓8 skip0 ✗0 nodata2 | elapsed 00:00:27 | ETA 00:37:30
```

### 2. 異常検知バックテスト

```bash
# 10 年間バックテスト
python scripts/anomaly_backtest.py

# 出力例
# ============================================================
# 📊 Backtest Results Summary
# ============================================================
# Signal                          Count  5D_Win%  5D_ExpRet  20D_Win%  20D_ExpRet
# 🟢 セリクラ反発狙い (買い)        1234   62.3%    1.23%      58.7%     2.45%
# 🔴 クライマックス警戒 (売り)      567    55.1%    0.87%      52.3%     1.12%
# ⚪️ NORMAL/NOISE                45678  50.2%    0.12%      50.5%     0.23%
```

### 3. マトリックスバックテスト

```bash
# 48 パターン評価
python scripts/matrix_backtest.py

# 出力例
# ============================================================
# 🏆 プロフィットファクター (PF) 上位 20 パターン
# ============================================================
# 時価総額        戦略              業種      保留期間  総取引数  勝率 (%)  平均リターン (%)  PF    最大 DD (%)  シャープレシオ
# 1000 億元以上  逆張り買い (Long)  全部      20        5678     67.8     3.45             2.34  -8.9       1.87
# 100 億~999 億元 逆張り買い (Long) 半导体    20        1234     65.3     2.87             1.98  -10.2      1.56
```

---

## 📝 カスタマイズガイド

### 新規戦略の追加

1. **戦略 JSON ファイル作成**

```json
// config/strategies/my_strategy.json
{
  "name": "My Custom Strategy",
  "description": "Custom anomaly detection strategy",
  "version": "1.0",
  "feature_params": {
    "vol_mean_window": 30,
    "volatility_window": 10,
    "ma_reference_window": 200
  },
  "filter_params": {
    "min_history_days": 120,
    "min_total_mv": 100000.0
  },
  "model_params": {
    "contamination": 0.02,
    "random_state": 42
  },
  "signal_params": {
    "buy_signal": {
      "label": "🟢 買いシグナル",
      "min_anomaly_score": 85.0,
      "max_price_change_pct": -0.02
    }
  },
  "backtest_params": {
    "exit_days": 20
  }
}
```

2. **エンジンで使用**

```python
engine = AnomalyEngine("shared_data/raw.duckdb", strategy_name="my_strategy")
```

### LLM クライアントの追加

1. **新規クライアントクラス作成**

```python
# src/core/my_llm_client.py
from src.core.base_ai_client import BaseAIClient

class MyLLMClient(BaseAIClient):
    def __init__(self, api_key: str):
        super().__init__(api_key)
        # 初期化処理

    async def get_analysis_async(self, system_prompt: str, user_content: str):
        # 非同期実装
        pass

    def get_analysis_sync(self, system_prompt: str, user_content: str):
        # 同期実装
        pass
```

2. **AIAnalyzer に登録**

```python
# src/ai/ai_analyzer.py の _create_client メソッドに追加
elif provider == "my_llm":
    return MyLLMClient(api_key=key)
```

3. **設定ファイルに追加**

```yaml
# shared_config/llm_models.yaml
cloud_models:
  - id: my-llm-model
    provider: my_llm
    enabled: true
```

---

## 🐛 既知の問題・制限事項

1. **メモリ使用量**: マトリックスバックテストは全期間データをメモリに展開するため、10GB 以上の RAM が必要
2. **処理時間**: 5000 銘柄 × 10 年間のスコアリングに 2-4 時間程度
3. **Ollama レイテンシ**: ローカル LLM は GPU メモリ不足により応答が遅くなる可能性
4. **並列処理**: ローカル LLM は GPU 競合防止のため `workers=1` 推奨

---

## 📚 関連ドキュメント

- [PROJECT.md](./PROJECT.md) - プロジェクト概要
- [README.md](./README.md) - 使い方
- [DASHBOARD_V2.md](./DASHBOARD_V2.md) - ダッシュボード v2 ガイド
- [config/strategies/anomaly_v1.json](./config/strategies/anomaly_v1.json) - 異常検知戦略設定

---

## 🤝 コントリビューション

バグ報告や機能提案は Issue でお願いします。

---

## 📄 ライセンス

既存のライセンスに準拠します。
