# yukizou アーキテクチャ図

---

## データフロー全体図

```
┌─────────────────────────────────────────────────────────────────────┐
│                        tushareP エコシステム                        │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                    ┌───────────────┴───────────────┐
                    │                               │
              market-base                     yukizou
          (データ収集・蓄積)              (AI 分析・バックテスト)
                    │                               │
                    │                               ├── AI 財務分析
                    │                               ├── AI 異常検知
                    │                               └── バックテスト
                    │                               │
                    └───────────────┬───────────────┘
                                    │
                          shared_data/
                          ├── raw.duckdb        (生データ)
                          ├── analysis.duckdb   (財務データ)
                          ├── analysis/         (AI 分析結果)
                          └── summary/          (サマリー)
                                    │
                                    │
                          market-insight / yukizou UI
                          (可視化・ダッシュボード)
```

---

## yukizou 内部アーキテクチャ

```
┌──────────────────────────────────────────────────────────────┐
│                         yukizou                               │
│                                                               │
│  ┌────────────────────────────────────────────────────────┐  │
│  │                   CLI エントリーポイント                 │  │
│  │                      run.py                             │  │
│  └────────────────────┬───────────────────────────────────┘  │
│                       │                                       │
│                       ▼                                       │
│  ┌────────────────────────────────────────────────────────┐  │
│  │                  AI 分析ワークフロー                    │  │
│  │              src/ai/ai_analyzer.py                      │  │
│  │                                                         │  │
│  │  - モデル管理 (DeepSeek/Gemini/Ollama)                 │  │
│  │  - バッチ処理 (直列/並列)                              │  │
│  │  - 結果 JSON 保存                                      │  │
│  └──────────┬──────────────────────────┬──────────────────┘  │
│             │                          │                      │
│             ▼                          ▼                      │
│  ┌──────────────────┐      ┌──────────────────────────┐     │
│  │  DataAdapter     │      │  LLM クライアント         │     │
│  │  (データ取得)    │      │  - DeepSeekClient        │     │
│  │                  │      │  - GeminiClient          │     │
│  │  - fina_indicator│      │  - OllamaClient          │     │
│  │  - 財務指標 JSON │      │                          │     │
│  └────────┬─────────┘      └──────────┬───────────────┘     │
│           │                           │                     │
│           └───────────┬───────────────┘                     │
│                       │                                     │
│                       ▼                                     │
│           shared_data/analysis/                             │
│           ai_{model_id}_financial_analysis.json             │
│                                                               │
└──────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────┐
│                  AI 異常検知エンジン                          │
│                                                               │
│  ┌────────────────────────────────────────────────────────┐  │
│  │              AnomalyEngine                              │  │
│  │              (src/core/anomaly_engine.py)               │  │
│  │                                                         │  │
│  │  1. raw.duckdb からデータ取得                           │  │
│  │  2. DuckDB Window 関数で特徴量計算                      │  │
│  │     - price_change_pct                                  │  │
│  │     - volume_zscore                                     │  │
│  │     - volatility                                        │  │
│  │  3. Isolation Forest で異常スコア計算                   │  │
│  │  4. シグナル分類 (買い/売り/観察)                       │  │
│  └────────────────────────────────────────────────────────┘  │
│                       │                                       │
│                       ▼                                       │
│           DataFrame (anomaly_score, signal, ...)             │
└──────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────┐
│                    バックテストエンジン                       │
│                                                               │
│  ┌────────────────────────────────────────────────────────┐  │
│  │              Backtester                                 │  │
│  │              (src/core/backtester.py)                   │  │
│  │                                                         │  │
│  │  1. generate_all_signals()                              │  │
│  │     - DuckDB で全特徴量一括生成                         │  │
│  │     - 日次 Isolation Forest (並列 n_jobs=2)            │  │
│  │                                                         │  │
│  │  2. evaluate_signals()                                  │  │
│  │     - 条件フィルタ (時価総額/期間/業種)                 │  │
│  │     - 将来リターン計算 (DuckDB ネイティブ)             │  │
│  │     - メトリクス計算                                   │  │
│  │       - 勝率、平均リターン、PF                          │  │
│  │       - 最大 DD、シャープレシオ                         │  │
│  └────────────────────────────────────────────────────────┘  │
│                       │                                       │
│                       ▼                                       │
│           data/backtest_results/                              │
│           bt_{strategy}_{timestamp}.json                      │
│           matrix_results_{timestamp}.csv                      │
│                                                               │
│  ┌────────────────────────────────────────────────────────┐  │
│  │              StrategyAdvisor                            │  │
│  │              (src/core/strategy_advisor.py)             │  │
│  │                                                         │  │
│  │  - バックテスト結果と現在シグナルを照合                │  │
│  │  - 業種・時価総額別の最適戦略を提案                    │  │
│  │  - 10 年/全期間の統計を比較                             │  │
│  └────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────┘
```

---

## バックテストスクリプト関係図

```
scripts/
├── anomaly_backtest.py
│   │
│   │  処理内容:
│   │  1. raw.duckdb から 10 年間データ取得
│   │  2. 日次 Isolation Forest スコアリング
│   │  3. シグナル分類 (買い/売り/観察)
│   │  4. 5 日/20 日先リターンで評価
│   │
│   └──► logs/anomaly_backtest_{date}.csv
│
└── matrix_backtest.py
    │
    │  処理内容:
    │  1. Backtester.generate_all_signals() で全期間スコアリング
    │  2. 48 パターンの条件で評価
    │     - 時価総額: 4 カテゴリ
    │     - 戦略: 順張り/逆張り
    │     - 業種: 32 カテゴリ
    │     - 保留期間: 5/10/20 日
    │  3. PF 上位 20 パターンを表示
    │
    ├──► data/backtest_results/matrix_results_{timestamp}.csv
    └──► logs/matrix_results_{timestamp}.csv
```

---

## LLM クライアント階層

```
src/core/
├── base_ai_client.py          # 抽象基底クラス
│   │
│   │  抽象メソッド:
│   │  - get_analysis_async()  # 非同期推論
│   │  - get_analysis_sync()   # 同期推論
│   │
│   ├──► deepseek_client.py    # DeepSeek API
│   │   │
│   │   │  - クラウド API
│   │   │  - 要 API キー
│   │   │  - 高速・高コスト
│   │
│   ├──► gemini_client.py      # Google Gemini
│   │   │
│   │   │  - クラウド API
│   │   │  - 要 API キー
│   │   │  - 高品質・中コスト
│   │
│   └──► ollama_client.py      # Ollama ローカル
│       │
│       │  - ローカルサーバー
│       │  - API キー不要
│       │  - 無料・低速
│       │  - エンドポイント:
│       │    - /api/chat (推奨)
│       │    - /api/generate (フォールバック)
```

---

## データ構造

```
shared_data/
├── raw.duckdb                    # 生データ
│   ├── daily                     # 日次株価データ
│   │   └── trade_date, ts_code, open, high, low, close, vol, pct_chg, amount
│   ├── basic                     # 基本情報 (日次)
│   │   └── trade_date, ts_code, turnover_rate, total_mv
│   └── stock_basic               # 銘柄マスター
│       └── ts_code, name, industry
│
├── analysis.duckdb               # 財務データ
│   └── fina_indicator            # 財務指標
│       └── ts_code, end_date, roe, roa, netprofit_margin, ...
│
├── analysis/                     # AI 分析結果
│   └── {ts_code}/
│       └── ai_{model_id}_financial_analysis.json
│
└── summary/                      # サマリー
    └── summary_{model_id}.json
```

---

## 設定ファイル

```
shared_config/
├── llm_models.yaml               # LLM モデル設定
│   ├── cloud_models:             # クラウド API
│   │   - id, provider, enabled
│   └── local_models:             # ローカル Ollama
│       - id, provider, api_url, model_name, enabled
│
└── prompts/
    └── financial_analysis.md     # AI 分析用システムプロンプト

yukizou/config/
└── strategies/
    └── anomaly_v1.json           # 異常検知戦略設定
        ├── feature_params
        ├── filter_params
        ├── model_params
        ├── signal_params
        └── backtest_params
```

---

## 処理パイプライン

```
┌─────────────────────────────────────────────────────────────┐
│                    AI 財務分析パイプライン                    │
│                                                             │
│  run.py all                                                 │
│    │                                                        │
│    ├─► AIAnalyzer 初期化                                    │
│    │     ├─ DuckDB 接続 (analysis.duckdb)                   │
│    │     ├─ LLM 設定読み込み (llm_models.yaml)              │
│    │     └─ プロンプト読み込み (financial_analysis.md)       │
│    │                                                        │
│    ├─► 全銘柄取得 (DataAdapter.get_all_symbols)             │
│    │                                                        │
│    ├─► モデル毎に処理 (モデル 1 → 全銘柄 → モデル 2)        │
│    │     │                                                  │
│    │     ├─► 銘柄 1: DataAdapter.get_financial_data         │
│    │     │     └─► LLM クライアントで分析                   │
│    │     │           └─► JSON 保存                          │
│    │     │                                                  │
│    │     ├─► 銘柄 2: ...                                    │
│    │     │                                                  │
│    │     └─► 銘柄 N: ...                                    │
│    │                                                        │
│    └─► (オプション) AISummaryAggregator.run                 │
│          └─► 全銘柄の AI 結果を集計・ランキング生成          │
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│                  異常検知・バックテストパイプライン           │
│                                                             │
│  matrix_backtest.py                                         │
│    │                                                        │
│    ├─► Backtester 初期化                                    │
│    │     └─ DuckDB 接続 (raw.duckdb)                        │
│    │                                                        │
│    ├─► Phase 1: 全期間スコアリング                          │
│    │     ├─ DuckDB Window 関数で特徴量計算                  │
│    │     ├─ 日次 Isolation Forest (並列 n_jobs=2)          │
│    │     └─ スコア付き DataFrame 生成                       │
│    │                                                        │
│    ├─► Phase 2: マトリックス評価 (48 パターン)              │
│    │     ├─ 時価総額 × 戦略 × 業種 × 保留期間               │
│    │     ├─ 条件フィルタ適用                                 │
│    │     ├─ 将来リターン計算 (DuckDB)                       │
│    │     └─ メトリクス計算                                 │
│    │                                                        │
│    └─► 結果出力                                             │
│          ├─ PF 上位 20 パターン表示                         │
│          ├─ CSV 保存 (data/backtest_results/)               │
│          └─ CSV 保存 (logs/)                                │
└─────────────────────────────────────────────────────────────┘
```
