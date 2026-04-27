# yukizou 異常検知・バックテスト関連モジュール一覧

**作成日**: 2026-04-03

---

## 概要

AI 財務分析 (`run.py`) を除く、以下の 3 つのコア機能に関連するモジュールとファイル構成を整理します：

1. **AI 異常検知エンジン** (AnomalyEngine)
2. **バックテストエンジン** (Backtester)
3. **戦略アドバイザー** (StrategyAdvisor)

---

## 📁 ファイル構成

```
yukizou/
│
├── config/
│   └── strategies/
│       └── anomaly_v1.json                    # 異常検知戦略設定
│
├── scripts/
│   ├── anomaly_backtest.py                    # 10 年間異常検知バックテスト
│   └── matrix_backtest.py                     # マトリックスバックテスト (48 パターン)
│
├── src/
│   └── core/
│       ├── anomaly_engine.py                  # AI 異常検知エンジン
│       ├── backtester.py                      # バックテストエンジン
│       └── strategy_advisor.py                # 戦略アドバイザー
│
├── data/
│   └── backtest_results/                      # バックテスト結果保存先
│       ├── bt_anomaly_v1_*.json
│       └── matrix_results_*.csv
│
└── logs/
    ├── anomaly_backtest_*.csv
    └── matrix_results_*.csv
```

---

## 🔧 モジュール詳細

### 1. AI 異常検知エンジン (AnomalyEngine)

| 項目 | 内容 |
|---|---|
| **ファイル** | `src/core/anomaly_engine.py` |
| **クラス** | `AnomalyEngine` |
| **目的** | Isolation Forest による売買シグナル抽出 |
| **データソース** | `shared_data/raw.duckdb` |
| **設定ファイル** | `config/strategies/anomaly_v1.json` |

#### 主要メソッド

| メソッド | 説明 |
|---|---|
| `__init__(db_path, strategy_name)` | エンジン初期化 |
| `_load_strategy(strategy_name)` | 戦略 JSON 読み込み |
| `fetch_latest_anomalies(target_date)` | 異常検知実行 |

#### 使用例

```python
from src.core.anomaly_engine import AnomalyEngine

engine = AnomalyEngine("shared_data/raw.duckdb", strategy_name="anomaly_v1")
df = engine.fetch_latest_anomalies()
```

#### 依存関係

- `sklearn.ensemble.IsolationForest` - 異常検知モデル
- `sklearn.preprocessing.StandardScaler` - データ標準化
- `duckdb` - データベース
- `pandas`, `numpy` - データ処理
- `config/strategies/anomaly_v1.json` - 戦略設定

---

### 2. バックテストエンジン (Backtester)

| 項目 | 内容 |
|---|---|
| **ファイル** | `src/core/backtester.py` |
| **クラス** | `Backtester` |
| **目的** | 戦略のパフォーマンス統計評価 |
| **データソース** | `shared_data/raw.duckdb` |
| **設定ファイル** | `config/strategies/anomaly_v1.json` |

#### 主要メソッド

| メソッド | 説明 |
|---|---|
| `__init__(db_path, strategy_name)` | エンジン初期化 |
| `generate_all_signals(start_date, end_date, industries)` | 全特徴量生成・スコアリング |
| `evaluate_signals(scored_df, matrix_cfg)` | シグナル評価 |
| `run(start_date, end_date, industries)` | 単一バックテスト実行 |

#### 内部関数

| 関数 | 説明 |
|---|---|
| `_score_daily(trade_date, daily, m_cfg)` | 日次スコアリング (並列処理用) |

#### 使用例

```python
from src.core.backtester import Backtester

bt = Backtester("shared_data/raw.duckdb", strategy_name="anomaly_v1")

# 全期間スコアリング
scored_df = bt.generate_all_signals(start_date=20160101, end_date=20260402)

# シグナル評価
matrix_cfg = {
    "start_date": 20160101,
    "end_date": 20260402,
    "min_mv": 100000.0,
    "max_mv": float('inf'),
    "is_short": False,
    "exit_days": 20
}
stats = bt.evaluate_signals(scored_df, matrix_cfg)
```

#### 依存関係

- `sklearn.ensemble.IsolationForest` - 異常検知モデル
- `sklearn.preprocessing.StandardScaler` - データ標準化
- `joblib.Parallel`, `joblib.delayed` - 並列処理
- `duckdb` - データベース
- `pandas`, `numpy` - データ処理
- `config/strategies/anomaly_v1.json` - 戦略設定

---

### 3. 戦略アドバイザー (StrategyAdvisor)

| 項目 | 内容 |
|---|---|
| **ファイル** | `src/core/strategy_advisor.py` |
| **クラス** | `StrategyAdvisor` |
| **目的** | バックテスト結果と現在シグナルを照合し最適戦略提案 |
| **データソース** | `yukizou/data/backtest_results/matrix_results_*.csv` |

#### 主要メソッド

| メソッド | 説明 |
|---|---|
| `__init__(data_dir)` | アドバイザー初期化 |
| `_load_csv(filename)` | CSV 読み込み |
| `get_market_cap_category(total_mv)` | 時価総額カテゴリ変換 |
| `get_recommendation(industry, total_mv, signal_label)` | 推奨戦略取得 |
| `_find_best_match(df, industry, mc_cat, strat_type)` | 最佳マッチ検索 |

#### 使用例

```python
from src.core.strategy_advisor import StrategyAdvisor
from pathlib import Path

advisor = StrategyAdvisor(Path("yukizou/data/backtest_results"))

rec = advisor.get_recommendation(
    industry="半导体",
    total_mv=5000000.0,
    signal_label="🟢 セリクラ反発狙い (買い)"
)

# 結果
# {
#   "market_cap_cat": "100 億~999 億元",
#   "strategy_type": "逆張り買い (Long)",
#   "10y": { "period": "20 日", "pf": "1.87", ... },
#   "full": { ... }
# }
```

#### 依存関係

- `pandas` - データ処理
- `data/backtest_results/matrix_results_server_768p_10 年間.csv` - 10 年統計
- `data/backtest_results/matrix_results_server_768p_全期間.csv` - 全期間統計

---

## 📊 バックテストスクリプト

### 1. anomaly_backtest.py

| 項目 | 内容 |
|---|---|
| **ファイル** | `scripts/anomaly_backtest.py` |
| **目的** | 10 年間異常検知バックテスト |
| **処理時間** | 数分 |
| **出力** | `logs/anomaly_backtest_{date}.csv` |

#### 処理内容

1. `raw.duckdb` から 10 年間データ取得
2. 日次 Isolation Forest スコアリング
3. シグナル分類 (買い/売り/観察)
4. 5 日/20 日先リターンで評価

#### 実行方法

```bash
python scripts/anomaly_backtest.py
```

#### 依存モジュール

- 直接インポート: なし (スタンドアロン)
- 使用ライブラリ: `sklearn`, `duckdb`, `pandas`, `numpy`

---

### 2. matrix_backtest.py

| 項目 | 内容 |
|---|---|
| **ファイル** | `scripts/matrix_backtest.py` |
| **目的** | マトリックスバックテスト (48 パターン) |
| **処理時間** | 数時間 |
| **出力** | `data/backtest_results/matrix_results_{timestamp}.csv` |

#### 処理内容

1. `Backtester.generate_all_signals()` で全期間スコアリング
2. 48 パターンの条件で評価
   - 時価総額: 4 カテゴリ
   - 戦略: 順張り/逆張り
   - 業種: 32 カテゴリ
   - 保留期間: 5/10/20 日
3. PF 上位 20 パターンを表示
4. CSV で全結果を保存

#### 実行方法

```bash
python scripts/matrix_backtest.py
```

#### 依存モジュール

- `src/core/backtester.py` - Backtester クラス
- 使用ライブラリ: `duckdb`, `pandas`

---

## ⚙️ 設定ファイル

### anomaly_v1.json

| 項目 | 内容 |
|---|---|
| **ファイル** | `config/strategies/anomaly_v1.json` |
| **目的** | 異常検知戦略設定 |
| **使用箇所** | AnomalyEngine, Backtester |

#### 設定項目

```json
{
  "name": "AI Anomaly Detection V1",
  "description": "...",
  "version": "1.0",
  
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
  },
  
  "backtest_params": {
    "exit_days": 20
  }
}
```

---

## 📦 出力データ

### バックテスト結果

| ファイル | 説明 | 出力元 |
|---|---|---|
| `data/backtest_results/bt_anomaly_v1_*.json` | 単一バックテスト結果 | `Backtester.run()` |
| `data/backtest_results/matrix_results_*.csv` | マトリックス結果 | `scripts/matrix_backtest.py` |
| `logs/anomaly_backtest_*.csv` | 10 年間バックテスト | `scripts/anomaly_backtest.py` |

### 戦略アドバイザー用データ

| ファイル | 説明 | 生成方法 |
|---|---|---|
| `data/backtest_results/matrix_results_server_768p_10 年間.csv` | 10 年統計 | 手動生成 |
| `data/backtest_results/matrix_results_server_768p_全期間.csv` | 全期間統計 | 手動生成 |

---

## 🔗 モジュール依存関係図

```
scripts/
├── anomaly_backtest.py          (スタンドアロン)
│   └─► sklearn, duckdb, pandas
│
└── matrix_backtest.py
    └─► src/core/backtester.py
        └─► sklearn, duckdb, pandas, joblib

src/core/
├── anomaly_engine.py
│   └─► sklearn, duckdb, pandas
│   └─► config/strategies/anomaly_v1.json
│
├── backtester.py
│   └─► sklearn, duckdb, pandas, joblib
│   └─► config/strategies/anomaly_v1.json
│
└── strategy_advisor.py
    └─► pandas
    └─► data/backtest_results/matrix_results_*.csv
```

---

## 📋 まとめ表

### コアモジュール

| モジュール | クラス | 所在フォルダ | 目的 |
|---|---|---|---|
| `anomaly_engine.py` | `AnomalyEngine` | `src/core/` | 異常検知 |
| `backtester.py` | `Backtester` | `src/core/` | バックテスト |
| `strategy_advisor.py` | `StrategyAdvisor` | `src/core/` | 戦略提案 |

### スクリプト

| スクリプト | 所在フォルダ | 目的 | 依存モジュール |
|---|---|---|---|
| `anomaly_backtest.py` | `scripts/` | 10 年間バックテスト | なし (スタンドアロン) |
| `matrix_backtest.py` | `scripts/` | マトリックスバックテスト | `src/core/backtester.py` |

### 設定ファイル

| ファイル | 所在フォルダ | 使用箇所 |
|---|---|---|
| `anomaly_v1.json` | `config/strategies/` | AnomalyEngine, Backtester |

### 出力データ

| データ | 所在フォルダ | 生成元 |
|---|---|---|
| `bt_anomaly_v1_*.json` | `data/backtest_results/` | Backtester.run() |
| `matrix_results_*.csv` | `data/backtest_results/` | matrix_backtest.py |
| `anomaly_backtest_*.csv` | `logs/` | anomaly_backtest.py |

---

## 🚀 使用例

### 異常検知のみ実行

```python
from src.core.anomaly_engine import AnomalyEngine

engine = AnomalyEngine("shared_data/raw.duckdb")
df = engine.fetch_latest_anomalies()
print(df[df['signal'] != "⚪️ NORMAL"])
```

### バックテスト実行

```python
from src.core.backtester import Backtester

bt = Backtester("shared_data/raw.duckdb", "anomaly_v1")
stats = bt.run(start_date=20160101, end_date=20260402)
print(stats)
```

### 戦略アドバイス取得

```python
from src.core.strategy_advisor import StrategyAdvisor
from pathlib import Path

advisor = StrategyAdvisor(Path("yukizou/data/backtest_results"))
rec = advisor.get_recommendation("半导体", 5000000.0, "🟢 セリクラ反発狙い (買い)")
print(rec)
```

### スクリプト実行

```bash
# 10 年間バックテスト
python scripts/anomaly_backtest.py

# マトリックスバックテスト
python scripts/matrix_backtest.py
```
