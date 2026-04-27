import pandas as pd

v1_df = pd.read_csv('/Users/kourins99/マイドライブ/tushareP/yukizou/logs/anomaly_results_20260304.csv')
v3_df = pd.read_csv('/Users/kourins99/マイドライブ/tushareP/yukizou-core/strategies/ANOMALY_REVERSAL_V3/results/ANOMALY_REVERSAL_V3/result_20260304.csv')

# Filter anomalies
v1_anom = v1_df[v1_df['signal'] != '⚪️ NORMAL']
v3_anom = v3_df[v3_df['signal'] != '⚪️ NORMAL']

print("V1 Anomalies count:", len(v1_anom))
print("V3 Anomalies count:", len(v3_anom))

print("\n--- V1 Anomalies (top 5) ---")
print(v1_anom[['ts_code', 'price_change_pct', 'volume_zscore', 'anomaly_score', 'signal']].head(5))

print("\n--- V3 Anomalies (top 5) ---")
print(v3_anom[['ts_code', 'price_change_pct', 'volume_zscore', 'signal']].head(5))

# Let's see some stocks in V1 not in V3
v1_only = v1_anom[~v1_anom['ts_code'].isin(v3_anom['ts_code'])]
print("\n--- V1 ONLY Anomalies count:", len(v1_only))
if len(v1_only) > 0:
    print(v1_only[['ts_code', 'price_change_pct', 'volume_zscore', 'anomaly_score', 'signal']].head(3))

# Let's see some stocks in V3 not in V1
v3_only = v3_anom[~v3_anom['ts_code'].isin(v1_anom['ts_code'])]
print("\n--- V3 ONLY Anomalies count:", len(v3_only))
if len(v3_only) > 0:
    print(v3_only[['ts_code', 'price_change_pct', 'volume_zscore', 'signal']].head(3))

# Print V3 rules applied
print("\nLet's check if V1 met V3 rules for buy:")
print("V1 anomalies meeting V3 Buy rule (price_change <= -0.03 & volume_zscore >= 2.0):")
print(len(v1_anom[(v1_anom['price_change_pct'] <= -0.03) & (v1_anom['volume_zscore'] >= 2.0)]))

