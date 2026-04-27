import pandas as pd
import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
import duckdb
import os
import argparse
import warnings
warnings.filterwarnings('ignore')

def main():
    print("=== yukizou AI Anomaly Detection Backtest ===")
    print("データソース: raw.duckdb (10年間全履歴)")
    
    db_path = "/Users/kourins99/マイドライブ/tushareP/shared_data/raw.duckdb"
    
    con = duckdb.connect(db_path, read_only=True)
    
    try:
        # データ取得とMA200のオンザフライ計算
        print("Fetching 10-year historical data for backtesting... (this may take a few seconds)")
        
        max_date_res = con.execute("SELECT MAX(trade_date) as md FROM daily").df()
        latest_date = max_date_res['md'].iloc[0]
        
        query = f"""
        WITH date_filter AS (
            SELECT MIN(trade_date) as start_date FROM (
                SELECT DISTINCT trade_date FROM daily
                WHERE trade_date <= {latest_date}
                ORDER BY trade_date DESC LIMIT 2500
            )
        )
        SELECT 
            trade_date, 
            ts_code, 
            close, 
            vol, 
            pct_chg,
            AVG(close) OVER (
                PARTITION BY ts_code 
                ORDER BY trade_date 
                ROWS BETWEEN 199 PRECEDING AND CURRENT ROW
            ) AS ma200_close
        FROM daily
        WHERE trade_date >= (SELECT start_date FROM date_filter)
        ORDER BY ts_code, trade_date
        """
        df = con.execute(query).df()
        print(f"Data loaded: {len(df):,} rows.")

        # === 1. 特徴量エンジニアリング ===
        print("Calculating features...")
        df['price_change_pct'] = df['pct_chg'] / 100.0
        
        df['vol_mean_30d'] = df.groupby('ts_code')['vol'].transform(lambda x: x.rolling(window=30, min_periods=10).mean())
        df['vol_std_30d'] = df.groupby('ts_code')['vol'].transform(lambda x: x.rolling(window=30, min_periods=10).std())
        df['volume_zscore'] = (df['vol'] - df['vol_mean_30d']) / df['vol_std_30d'].replace(0, np.nan)
        
        df['volatility_10d'] = df.groupby('ts_code')['price_change_pct'].transform(lambda x: x.rolling(window=10, min_periods=5).std())

        # === 2. 将来リターンの計算 ===
        print("Calculating forward returns...")
        df['fwd_close_5d'] = df.groupby('ts_code')['close'].shift(-5)
        df['fwd_close_20d'] = df.groupby('ts_code')['close'].shift(-20)
        
        df['return_5d_pct'] = (df['fwd_close_5d'] - df['close']) / df['close']
        df['return_20d_pct'] = (df['fwd_close_20d'] - df['close']) / df['close']

        df = df.dropna(subset=['price_change_pct', 'volume_zscore', 'volatility_10d']).copy()

        # === 3. 日次 IsolationForest スコアリング ===
        print("Running daily IsolationForest scoring...")
        dates = sorted(df['trade_date'].unique())
        features = ['price_change_pct', 'volume_zscore', 'volatility_10d']
        
        scored_dfs = []
        for i, date in enumerate(dates):
            if i % 200 == 0:
                print(f"  -> Scoring date {i}/{len(dates)} ({date})")
                
            daily_df = df[df['trade_date'] == date].copy()
            if len(daily_df) < 50:
                continue
                
            X = daily_df[features].fillna(0).values
            scaler = StandardScaler()
            X_scaled = scaler.fit_transform(X)
            
            model = IsolationForest(contamination=0.02, random_state=42)
            model.fit(X_scaled)
            
            dist = model.decision_function(X_scaled)
            min_dist, max_dist = dist.min(), dist.max()
            if max_dist > min_dist:
                daily_df['anomaly_score'] = 100 * (1 - (dist - min_dist) / (max_dist - min_dist))
            else:
                daily_df['anomaly_score'] = 0
                
            scored_dfs.append(daily_df)

        final_df = pd.concat(scored_dfs, ignore_index=True)
        
        # === 4. シグナル分類 (10年バックテスト新基準) ===
        print("Applying Signal Labels...")
        def classify_signal(row):
            score = row['anomaly_score']
            price_chg = row['price_change_pct']
            vol_z = row['volume_zscore']
            
            if score >= 90 and price_chg < -0.03:
                return "🟢 セリクラ反発狙い (買い)"
            if score >= 80 and price_chg > 0 and vol_z > 2.0:
                return "🔴 クライマックス警戒 (売り)"
            return "⚪️ NORMAL/NOISE"

        final_df['signal'] = final_df.apply(classify_signal, axis=1)
        testable_df = final_df.dropna(subset=['return_5d_pct'])

        # === 5. バックテスト結果集計 ===
        print("\n" + "="*60)
        print("📊 Backtest Results Summary")
        print("="*60)
        
        signal_types = [
            "🟢 セリクラ反発狙い (買い)",
            "🔴 クライマックス警戒 (売り)", 
            "⚪️ NORMAL/NOISE"
        ]
        
        results = []
        for sig in signal_types:
            sig_df = testable_df[testable_df['signal'] == sig]
            count = len(sig_df)
            
            if count == 0:
                continue
                
            win_rate_5d = (sig_df['return_5d_pct'] > 0).mean() * 100
            win_rate_20d = (sig_df['return_20d_pct'] > 0).mean() * 100
            exp_ret_5d = sig_df['return_5d_pct'].mean() * 100
            exp_ret_20d = sig_df['return_20d_pct'].mean() * 100
            
            results.append({
                'Signal': sig,
                'Count': count,
                '5D_Win%': f"{win_rate_5d:.1f}%",
                '5D_ExpRet': f"{exp_ret_5d:.2f}%",
                '20D_Win%': f"{win_rate_20d:.1f}%",
                '20D_ExpRet': f"{exp_ret_20d:.2f}%"
            })

        result_summary = pd.DataFrame(results)
        print(result_summary.to_string(index=False))

        # ログエクスポート
        log_dir = "/Users/kourins99/マイドライブ/tushareP/yukizou/logs"
        os.makedirs(log_dir, exist_ok=True)
        # 日付は最終日
        latest_trade_date = sorted(dates)[-1]
        summary_path = os.path.join(log_dir, f"anomaly_backtest_{latest_trade_date}.csv")
        result_summary.to_csv(summary_path, index=False, encoding='utf-8-sig')
        print(f"\n✅ Logs exported to {summary_path}")
        
    finally:
        con.close()

if __name__ == "__main__":
    main()
