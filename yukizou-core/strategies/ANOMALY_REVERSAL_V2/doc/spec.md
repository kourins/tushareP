# 市場歪み検知エンジン V2 数理仕様書 (Historical Percentile 版)

## 1. 概要 (Overview)
本ドキュメントは `ANOMALY_REVERSAL_V2` 戦略における異常検知・分類の数学的根拠を定義する。
V1での知見を活かし、**Isolation Forest** による異常検知の結果を「過去30年の歴史的分布」にマッピングすることで、絶対的な希少性を評価する。

## 2. 2段階パイプライン (Two-Stage Pipeline)

### Stage 1: 異常スコアリング (Isolation Forest)
マクロな市場データから、他銘柄と異なる振る舞いをする銘柄を孤立させる。

$s(x, n) = 2^{-\frac{E(h(x))}{c(n)}}$

- **異常閾値**: 歴史的パーセンタイルランクの上位 0.3%（設定値: `99.7` 以上のスコア）を「真の異常」として抽出。
- **次元**: 3次元空間 $X = [f_1, f_2, f_3]$
  - $f_1$: 価格変動率 (Price Change Percentage)
  - $f_2$: 売買代金Zスコア (Amount Z-Score)
  - $f_3$: ボラティリティ・スパイク (Relative Volatility Index)

#### 歴史的ランク変換 (Scoring)
Isolation Forest の生出力 $d$ に対し、学習データ全体の分布曲線 $\Phi$ を用いてスコア化する。

$\text{Score} = \Phi(d) \times 100$

- **意味**: スコア 99.7 は「過去30年の全データの中で上位 0.3% に入るほど異常な動き」であることを保証する。

### Stage 2: 異常の自己解釈 (MiniBatchKMeans Clustering)
「真の異常」として抽出された高次元群に対し、教師なし学習を行い、似た性質を持つ異常群（クラスター）を安定的に分類する。

$\text{arg min}_S \sum_{i=1}^k \sum_{x \in S_i} \|x - \mu_i\|^2$

- **クラスター数**: 固定 4 クラスター。
- **重心解析**: 生データに逆変換（Inverse Transform）した重心座標を用いて、クラスターの性質を直感的なラベルとして付与する。

## 3. 実行モードと基準
- **predict モード (Scoring Mode: "absolute")**
  - 学習時に算出された歴史的境界線を用い、普遍的な「極値」として評価する。
  - 市場全体が静かな日は検知件数が 0 になり、相場が荒れている日は大量に検知される。

- **fit_predict モード (Scoring Mode: "relative")**
  - 実行時の母集団の中での相対的な順位を用いて評価する。
