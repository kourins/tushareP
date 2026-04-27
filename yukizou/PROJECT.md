# yukizou — 次世代投資戦略プラットフォーム

**最終更新: 2026-03-28**

---

## プロジェクト概要

`yukizou` は、AIを駆使した多角的な相場分析と財務診断を統合した、次世代の投資戦略プラットフォームです。
単なる財務分析エンジンから、市場の「歪み」を検知する異常検知エンジン、およびそれらを可視化するダッシュボードを備えた総合環境へと進化しました。

### 主要機能
1.  **AI財務分析**: market-base の JSON データを元に、LLM（Gemini/Deepseek 等）を用いて財務状況を多角的にスコアリング・要約。
2.  **AI異常検知 (Anomaly Detection)**: `raw.duckdb` の全履歴データを活用し、Isolation Forest で「セリクラ反発」と「天井圏」を自動検知。
3.  **統合ダッシュボード**: Streamlit による直感的な Web UI で、分析結果やバックテストの優位性を可視化。

---

## 技術スタック

| カテゴリ | 技術 | 用途 |
|---|---|---|
| **Language** | Python 3.9+ | 主要開発言語 |
| **Analysis** | scikit-learn (Isolation Forest), pandas | 異常検知、統計計算 |
| **Database** | DuckDB | `raw.duckdb` / `analysis.duckdb` 高速分析 |
| **UI** | Streamlit | Web ダッシュボード / 可視化 |
| **Generative AI**| Gemini API, Deepseek API / Ollama | 財務コメント生成・要約 |

---

## ディレクトリ構成

```text
yukizou/
├── app.py                        # Streamlit Web UI エントリーポイント (新・本拠地)
├── run.py                        # AI財務分析バッチ実行 (CLI)
├── PROJECT.md
├── README.md
├── requirements.txt
├── config/                       # 設定フォルダ
│   ├── prompts/                  # LLM プロンプト定義
│   └── llm_models.yaml           # LLM モデル接続設定
├── scripts/                      # 分析・バックテスト用スクリプト
│   ├── anomaly_backtest.py       # 10年/35年 異常検知バックテスト
│   └── matrix_backtest.py        # マトリックスバックテスト (48パターン)
├── src/                          # ソースコード
│   ├── ai/                       # AI分析ワークフロー
│   │   ├── ai_analyzer.py        # LLMバッチ処理エンジン
│   │   └── ai_summary_aggregator.py # サマリー/ランキング生成
│   ├── core/                     # エンジンコア
│   │   ├── anomaly_engine.py     # 異常検知エンジン (Isolation Forest)
│   │   ├── backtester.py         # バックテストエンジン
│   │   └── strategy_advisor.py   # 戦略アドバイザー
│   ├── views/                    # Streamlit 画面コンポーネント
│   │   └── components/           # UI コンポーネントライブラリ
│   └── utils/                    # ユーティリティ
└── data/                         # ローカルデータ出力
    └── backtest_results/         # バックテスト結果
```

---

## 📚 ドキュメント

| ドキュメント | 説明 |
|---|---|
| [ML_BACKTEST_GUIDE.md](./ML_BACKTEST_GUIDE.md) | 機械学習・バックテスト詳細ガイド |
| [ARCHITECTURE.md](./ARCHITECTURE.md) | アーキテクチャ図とデータフロー |
| [QUICK_REFERENCE.md](./QUICK_REFERENCE.md) | クイックリファレンス |
| [DASHBOARD_V2.md](./DASHBOARD_V2.md) | ダッシュボード v2 ガイド |

---

## PJ 間エコシステム

`yukizou` は今後、分析基盤の「中心」として全データを集約・評価します。

| PJ | 役割 | 連携データ |
|---|---|---|
| **market-base** | データ収集・抽出 | キャッシュされた財務 JSON / raw.duckdb |
| **yukizou** | **分析・評価・UI** | **(Core) 全ての分析ロジックと閲覧画面** |
| **market-insight**| 旧・閲覧ツール | (縮小予定) 基本チャート閲覧のみ |

---

## ロードマップ

| 状況 | ステータス | 内容 |
|---|---|---|
| ✅ 統合 | 完了 | AI異常検知エンジン (V字反発) の完全移行 |
| ✅ 統合 | 完了 | `raw.duckdb` へのデータソース直結 |
| ✅ UI化 | 完了 | Streamlit ダッシュボード基盤の構築 |
| 📋 追加 | 進行中 | AI財務分析結果（コメント）の UI 統合表示 |
| 📋 追加 | 予定 | CANSLIM 等の定量的スクリーニング結果の統合 |
| 📋 拡張 | 予定 | 増分データに対する AI スコアリングの自動実行 |

