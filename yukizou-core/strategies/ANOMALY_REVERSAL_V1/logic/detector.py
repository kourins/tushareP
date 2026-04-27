import pandas as pd
import numpy as np
import joblib
import os
import json
from typing import Optional
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import RobustScaler
from sklearn.cluster import MiniBatchKMeans
from src.interfaces.base_detector import BaseDetector


class StrategyDetector(BaseDetector):
    """
    市場歪み検知エンジン V1: Isolation Forest + K-Means 自己組織化 (Robust 版)
    """
    def __init__(self, config):
        super().__init__(config)
        self.scaler = None
        self.model = None  # Isolation Forest
        self.kmeans = None # MiniBatchKMeans
        self.cluster_info = {} # クラスター解説
        self.features = getattr(self.config, 'features', ['pct_chg', 'amount_chg', 'turnover_rate_f'])
        self.feature_names = self.features.copy()  # 未学習時でも安全に参照可能に
        self.dist_percentiles = None # 0.1%刻みの1000段階パーセンタイル配列
        self.anomaly_threshold = getattr(
            self.config.model_params, 'anomaly_percentile_threshold', 95.0
        )

    # ---- ライフサイクルフック ----

    def validate(self) -> bool:
        """ストラテジーの前提条件を検証する"""
        if not self.features:
            raise ValueError("特徴量リストが空です。")
        model_p = self.config.model_params
        if model_p.kmeans_clusters < 1:
            raise ValueError("kmeans_clusters は1以上を指定してください。")
        if not (0 < model_p.anomaly_percentile_threshold < 100):
            raise ValueError("anomaly_percentile_threshold は0〜100の範囲を指定してください。")
        return True

    def get_required_columns(self) -> Optional[list[str]]:
        """
        [Pillar 2: メモリ最適化] 抽出カラムの最小化
        config.output_columns にある追加カラムも含めて返却する。
        """
        base_cols = ['trade_date', 'ts_code']
        extra_cols = getattr(self.config, 'output_columns', [])
        # 重複を排除しつつリストで返す
        return list(dict.fromkeys(base_cols + self.features + extra_cols))

    def preprocess(self, df: pd.DataFrame) -> pd.DataFrame:
        """検知前処理 — 日付フィルタ（base） + 必要に応じて特徴量エンジニアリングを追加"""
        df = super().preprocess(df)  # date_range によるフィルタを適用
        # 必要に応じて追加の前処理をここに記述
        return df

    def postprocess(self, df: pd.DataFrame) -> pd.DataFrame:
        """検知後処理 — 結果の整形や追加カラムの付与"""
        # 現時点では特別な後処理なし（必要に応じて拡張可能）
        return df

    # ---- 既存ロジック ----

    def fit(self, df: pd.DataFrame) -> None:
        """Isolation Forest と MiniBatchKMeans を学習し、内部状態を保存する"""
        # エッジケース保護: データ不足チェック
        valid_df = df.dropna(subset=self.features)
        if len(valid_df) < 50:
            self.kmeans = None
            self.cluster_info = {}
            return

        # 1. 前処理 (外れ値に強い RobustScaler を採用)
        X = valid_df[self.features]
        self.scaler = RobustScaler()
        X_scaled = self.scaler.fit_transform(X)
        self.feature_names = self.features.copy()

        # 2. Isolation Forest 学習
        model_p = self.config.model_params
        self.model = IsolationForest(
            contamination=model_p.contamination,
            random_state=model_p.random_state,
            n_jobs=-1
        )
        self.model.fit(X_scaled)

        dist = self.model.decision_function(X_scaled)

        # 異常度を計算（Isolation Forest は低い値ほど異常なので、符号を反転させて大きいほど異常とする）
        anomaly_intensity = -dist

        # 0.0% から 100.0% まで 0.1% 刻みで 1000段階の歴史的境界値を保存する
        self.dist_percentiles = np.percentile(anomaly_intensity, np.linspace(0, 100, 1000))

        # AIスコア（0〜100点）への変換: 自分が歴史上の境界値リストのどこに位置するか（searchsorted）を調べる
        # indices は 0 〜 1000 の値になるため、10.0 で割ると 0.0 〜 100.0 のスコア（パーセンタイルランク）になる
        indices = np.searchsorted(self.dist_percentiles, anomaly_intensity)
        scores = indices / 10.0

        # 指定AIスコア以上の「真の歴史的異常」のみを抽出（ハードスコア制）
        # ※ relative モード時は指定できないため、K-Means は歴史的絶対スコアで行う
        anomaly_mask = scores >= model_p.anomaly_percentile_threshold
        X_anomaly = X_scaled[anomaly_mask]

        # エッジケース保護: 異常データ数がクラスター数より少ない場合
        if len(X_anomaly) < model_p.kmeans_clusters:
            self.kmeans = None
            self.cluster_info = {}
            return

        # MiniBatchKMeans の採用 (30年データ対応の高速化)
        self.kmeans = MiniBatchKMeans(
            n_clusters=model_p.kmeans_clusters,
            n_init=model_p.kmeans_n_init,
            random_state=model_p.random_state,
            batch_size=1024,  # デフォルトバッチサイズ
            max_iter=300,
            compute_labels=True
        )
        self.kmeans.fit(X_anomaly)
        self._analyze_clusters()

    def _analyze_clusters(self):
        """各クラスターの重心を解析し、支配的な特徴量を特定する"""
        if self.kmeans is None:
            return

        scaled_centroids = self.kmeans.cluster_centers_
        # メタデータ出力および人間向けの解釈のため、スケーリングを逆変換して生データに戻す
        raw_centroids = self.scaler.inverse_transform(scaled_centroids)
        self.cluster_info = {}

        # 表示名を短縮するためのマッピング
        short_names = {
            'pct_chg': 'Price',
            'amount_chg': 'Amt',
            'turnover_rate_f': 'Vola',
            'industry_pct_chg': 'IndP',
            'market_pct_chg': 'MktP',
            'industry_relative_pct_chg': 'IndRel',
            'market_relative_pct_chg': 'MktRel'
        }

        for i in range(len(scaled_centroids)):
            scaled_center = scaled_centroids[i]
            raw_center = raw_centroids[i]

            # 生データ（Raw）の値で dominant_features を生成 (読みやすく丸める)
            dominant_dict = {self.features[j]: round(float(raw_center[j]), 4) for j in range(len(self.features))}

            # クラスターのラベル（High/Low）は、スケーリング値（中央値からの乖離）で判定
            feat_vals = [(self.features[j], float(scaled_center[j])) for j in range(len(self.features))]
            feat_vals.sort(key=lambda x: abs(x[1]), reverse=True)

            # 絶対値が0.5以上（中央値から0.5IQR以上離れている）特徴量をラベルに組み込む
            label_parts = []
            for f, v in feat_vals:
                if abs(v) > 0.5:
                    direction = "High" if v > 0.0 else "Low"
                    label_parts.append(f"{direction}_{short_names.get(f, f)}")

            if not label_parts:
                # 突出した特徴がない場合
                label_parts = ["Mixed"]

            # ラベル名生成: 例 C0_[High_Price,Low_Amt]
            label_str = ",".join(label_parts)
            label = f"Cluster_{i} [{label_str}]"

            self.cluster_info[i] = {
                "dominant_features": dominant_dict,
                "human_label": label
            }

    def predict(self, df: pd.DataFrame) -> pd.DataFrame:
        """学習済みモデルを用いて、絶対基準でスコアとクラスターIDを付与する"""
        return self._detect(df, scoring_mode="absolute")

    def _detect(self, df: pd.DataFrame, scoring_mode: str) -> pd.DataFrame:
        target_df = df.copy()

        # 初期値セット (-1は正常)
        target_df['anomaly_score'] = 0.0
        target_df['cluster_id'] = -1
        target_df['dominant_features'] = "{}"
        target_df['human_label'] = "⚪️ NORMAL"
        target_df['signal'] = "⚪️ NORMAL"  # エンジン互換用
        target_df['scoring_mode'] = scoring_mode

        if self.model is None or self.scaler is None:
            return target_df

        valid_df = target_df.dropna(subset=self.features)
        if len(valid_df) == 0:
            return target_df

        # 特徴量抽出とスケール変換
        X = valid_df[self.features]
        X_scaled = self.scaler.transform(X)

        # 異常度スコアの計算とパーセンタイル変換
        dist = self.model.decision_function(X_scaled)
        anomaly_intensity = -dist

        if scoring_mode == "absolute" and self.dist_percentiles is not None:
            # 絶対評価: 学習時に作成した歴史的パーセンタイル分布からランキング（0〜100点）を算出
            # 自分が歴史上(30年)どれほど異常な位置にいるかがダイレクトに計算される
            indices = np.searchsorted(self.dist_percentiles, anomaly_intensity)
            scores = indices / 10.0
            # 抽出は絶対スコア閾値（例: 95点）でバッサリと切る。これにより平穏な日の抽出数は激減・ゼロになる。
            threshold = self.config.model_params.anomaly_percentile_threshold
        else:
            # 相対評価: その日の中だけでの順位（0〜100点）を算出
            # np.argsort().argsort() で順位を出し、パーセンタイルに変換
            scores = (np.argsort(np.argsort(anomaly_intensity)) / max(1, (len(anomaly_intensity) - 1))) * 100.0
            # この日の相対スコアが指定閾値以上なら出力 (毎日必ずX%が抽出される)
            threshold = self.config.model_params.anomaly_percentile_threshold

        target_df.loc[valid_df.index, 'anomaly_score'] = scores

        # クラスタリング評価
        anomaly_indices = valid_df.index[scores >= threshold]

        if self.kmeans is not None and len(anomaly_indices) > 0:
            X_anomaly = self.scaler.transform(target_df.loc[anomaly_indices, self.features])
            c_ids = self.kmeans.predict(X_anomaly)

            # 結果を埋め込む
            target_df.loc[anomaly_indices, 'cluster_id'] = c_ids

            for i in range(len(anomaly_indices)):
                idx = anomaly_indices[i]
                cid = c_ids[i]
                info = self.cluster_info.get(cid, {})
                label = info.get("human_label", f"Cluster_{cid}")
                target_df.loc[idx, 'human_label'] = label
                target_df.loc[idx, 'signal'] = label  # エンジン互換用
                target_df.loc[idx, 'dominant_features'] = json.dumps(info.get("dominant_features", {}))

        return target_df

    def save_model(self, filepath: str) -> None:
        """Isolation Forest, MiniBatchKMeans, Scaler, 各種パラメータを完全保存する"""
        if self.model and self.scaler:
            dirname = os.path.dirname(filepath)
            if dirname:
                os.makedirs(dirname, exist_ok=True)
            joblib.dump({
                'model': self.model,
                'scaler': self.scaler,
                'kmeans': self.kmeans,
                'cluster_info': self.cluster_info,
                'dist_percentiles': self.dist_percentiles,
                'features': self.features,  # 特徴量名リストを保存
                'feature_names': self.feature_names,  # 学習時の特徴量名
                # ※ config は保存しない。推論時は常に最新の strategy.json を参照する
            }, filepath)

    def load_model(self, filepath: str) -> None:
        """ディスクから全モデルを完全に読み込む"""
        data = joblib.load(filepath)
        self.model = data['model']
        self.scaler = data['scaler']
        self.kmeans = data.get('kmeans')
        self.cluster_info = data.get('cluster_info', {})
        self.dist_percentiles = data.get('dist_percentiles', None)

        # 特徴量名の復元
        self.features = data.get('features', ['pct_chg', 'amount_chg', 'turnover_rate_f'])
        self.feature_names = data.get('feature_names', self.features.copy())

        # ※ config は上書きしない。パイプラインからセットされた最新の strategy.json の設定を使い続ける
