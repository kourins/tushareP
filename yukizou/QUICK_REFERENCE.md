# yukizou クイックリファレンス

---

## 🚀 主要コマンド

### AI 財務分析

```bash
# 単一銘柄
python run.py 600519.SH

# 複数銘柄
python run.py 600519.SH 601899.SH

# 全銘柄 (ローカル LLM)
python run.py all

# 全銘柄 (並列・クラウド API 向け)
python run.py all --workers 3

# 先頭 100 銘柄
python run.py all --limit 100

# 500 番目から 100 銘柄
python run.py all --offset 500 --limit 100

# モデル指定
python run.py all --models qwen2.5-7b

# 強制再分析
python run.py all --force

# サマリー生成
python run.py summary

# モデル一覧表示
python run.py --list-models
```

### バックテスト

```bash
# 10 年間異常検知バックテスト
python scripts/anomaly_backtest.py

# マトリックスバックテスト (48 パターン)
python scripts/matrix_backtest.py
```

---

## 📁 主要ファイル

| ファイル | 説明 |
|---|---|
| `run.py` | AI 財務分析 CLI エントリー |
| `src/core/anomaly_engine.py` | 異常検知エンジン |
| `src/core/backtester.py` | バックテストエンジン |
| `src/core/strategy_advisor.py` | 戦略アドバイザー |
| `src/ai/ai_analyzer.py` | AI 分析バッチ処理 |
| `config/strategies/anomaly_v1.json` | 異常検知戦略設定 |
| `shared_config/llm_models.yaml` | LLM モデル設定 |

---

## 🔧 Python API

### 異常検知

```python
from src.core.anomaly_engine import AnomalyEngine

engine = AnomalyEngine("shared_data/raw.duckdb")
df = engine.fetch_latest_anomalies()
```

### バックテスト

```python
from src.core.backtester import Backtester

bt = Backtester("shared_data/raw.duckdb", "anomaly_v1")
scored_df = bt.generate_all_signals(start_date=20160101, end_date=20260402)
stats = bt.evaluate_signals(scored_df, matrix_cfg)
```

### 戦略アドバイザー

```python
from src.core.strategy_advisor import StrategyAdvisor
from pathlib import Path

advisor = StrategyAdvisor(Path("yukizou/data/backtest_results"))
rec = advisor.get_recommendation("半导体", 5000000.0, "🟢 セリクラ反発狙い (買い)")
```

### AI 分析

```python
from src.ai.ai_analyzer import AIAnalyzer

analyzer = AIAnalyzer("shared_data/analysis.duckdb")
analyzer.run("600519.SH")
```

---

## 📊 出力データ

### AI 分析結果

```
shared_data/analysis/{ts_code}/ai_{model_id}_financial_analysis.json
```

### バックテスト結果

```
data/backtest_results/
├── bt_anomaly_v1_20260403_123456.json
└── matrix_results_20260403_123456.csv
```

### ログ

```
logs/
├── anomaly_backtest_20260402.csv
└── matrix_results_20260403_123456.csv
```

---

## 🎯 戦略設定 (anomaly_v1.json)

### 特徴量

```json
{
  "feature_params": {
    "vol_mean_window": 30,
    "volatility_window": 10,
    "ma_reference_window": 200
  }
}
```

### シグナル条件

```json
{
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

---

## 📈 評価メトリクス

| メトリクス | 説明 | 目安 |
|---|---|---|
| **PF** | 総利益/総損失 | > 1.5 良好, > 2.0 優秀 |
| **勝率** | 勝ちトレード 割合 | > 55% 良好 |
| **シャープレシオ** | リスク調整後リターン | > 1.0 良好 |
| **最大 DD** | 最大ドローダウン | < -15% 要注意 |

---

## 🐛 トラブルシューティング

### モデルが見つからない

```bash
# モデル一覧表示
python run.py --list-models
```

### データがない

```bash
# market-base でデータ収集
cd ../market-base
python manage.py batch daily
python manage.py distribution
```

### Ollama に接続できない

```bash
# Ollama サーバー確認
curl http://100.108.54.85:11434/api/tags

# 環境変数で URL 設定
export OLLAMA_API_URL=http://100.108.54.85:11434
```

### メモリ不足

```python
# backtester.py のメモリ制限を調整
con.execute("PRAGMA memory_limit='10GB'")  # → '5GB' に下げる
```

---

## 📚 詳細ドキュメント

- [ML_BACKTEST_GUIDE.md](./ML_BACKTEST_GUIDE.md) - 機械学習・バックテスト詳細ガイド
- [ARCHITECTURE.md](./ARCHITECTURE.md) - アーキテクチャ図
- [DASHBOARD_V2.md](./DASHBOARD_V2.md) - ダッシュボード v2 ガイド
- [PROJECT.md](./PROJECT.md) - プロジェクト概要
