#!/usr/bin/env python3
"""
一括マトリックス・バックテスト実行スクリプト
1回のAI推論（全期間）をベースに、条件を組み合わせて超高速で48パターンのバックテストを評価します。
"""

import sys
import os
import pandas as pd
import duckdb
from datetime import datetime

# プロジェクトのパスを追加 (yukizou/scripts から yukizou/src を指す)
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'src'))

from core.backtester import Backtester

def main():
    print("=== 🚀 超高速マトリックス・バックテスト (全期間・セクター分析版) ===")
    
    # プロジェクトルート (tushareP) を指す
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    db_path = os.path.join(project_root, 'shared_data', 'raw.duckdb')
    strategy_name = "anomaly_v1"
    
    bt = Backtester(db_path, strategy_name)
    
    # 全期間の開始日を取得
    con_temp = duckdb.connect(db_path, read_only=True)
    full_start_date = con_temp.execute('SELECT MIN(trade_date) FROM daily').fetchone()[0]
    latest_date = con_temp.execute('SELECT MAX(trade_date) FROM daily').fetchone()[0]
    con_temp.close()
    
    print(f"全期間データ日付: {full_start_date} 〜 {latest_date}")

    print("\n[Phase 1/2] 全期間のAI特徴量生成とスコアリング (これに非常に時間がかかります)")
    # 全期間にわたってスコア済みデータを生成
    scored_df = bt.generate_all_signals(start_date=full_start_date, end_date=latest_date)
    
    if scored_df.empty:
        print("エラー: シグナルデータが生成できませんでした。")
        return
        
    print(f"✅ 生成完了: {len(scored_df)}行のスコア済みデータ")

    # 条件の組み合わせ定義
    # 時価総額設定 (単位: 万元)
    market_caps = [
        {"name": "全部(10億RMB~)", "min": 100000.0, "max": float('inf')},
        {"name": "1000億元以上", "min": 10000000.0, "max": float('inf')},
        {"name": "100億~999億元", "min": 1000000.0, "max": 10000000.0},
        {"name": "10億~99億元", "min": 100000.0, "max": 1000000.0}
    ]
    
    # 売買戦略の名称
    strategies = [
        {"name": "順張り売り(Short)", "is_short": True},
        {"name": "逆張り買い(Long)", "is_short": False}
    ]
    
    # 評価する主要セクター (DBから取得した人気業種)
    industries = ["全部", "元器件", "半导体", "软件服务", "通信设备", "专用机械", "电气设备", "汽车配件", "汽车整车", "化工原料", "医疗保健", "化学制药", "生物制药", "证券", "银行", "保险", "全国地产", "煤炭开采", "普钢", "特种钢", "黄金", "小金属", "铝", "铜", "火力发电", "水力发电", "供气供热", "环境保护", "互联网", "白酒", "乳制品", "食品"]
    # 保留期間
    exit_days_list = [5, 10, 20]
    
    results = []
    total_patterns = len(market_caps) * len(strategies) * len(industries) * len(exit_days_list)
    print(f"\n[Phase 2/2] マトリックス評価を実行中 (全{total_patterns}パターン)...")
    current = 0
    
    for mc in market_caps:
        for strat in strategies:
            for ind in industries:
                for ed in exit_days_list:
                    current += 1
                    matrix_cfg = {
                        "start_date": full_start_date,
                        "end_date": latest_date,
                        "min_mv": mc["min"],
                        "max_mv": mc["max"],
                        "is_short": strat["is_short"],
                        "exit_days": ed
                    }
                    
                    sys.stdout.write(f"\rプログレス: {current}/{total_patterns}")
                    sys.stdout.flush()
                    
                    # セクターフィルタリング
                    temp_df = scored_df
                    if ind != "全部":
                        temp_df = scored_df[scored_df['industry'] == ind]
                    
                    if temp_df.empty:
                        continue
                        
                    try:
                        stats = bt.evaluate_signals(temp_df, matrix_cfg)
                        
                        if "error" in stats:
                            record = {
                                "時価総額": mc["name"], "戦略": strat["name"], "業種": ind, "保留期間": ed,
                                "総取引数": 0, "勝率(%)": 0.0, "平均リターン(%)": 0.0, "PF": 0.0, "最大DD(%)": 0.0, "シャープレシオ": 0.0
                            }
                        else:
                            record = {
                                "時価総額": mc["name"], "戦略": strat["name"], "業種": ind, "保留期間": ed,
                                "総取引数": stats["total_trades"], "勝率(%)": stats["win_rate"], 
                                "平均リターン(%)": stats["avg_return"], "PF": stats["profit_factor"], 
                                "最大DD(%)": stats["max_drawdown"], "シャープレシオ": stats["sharpe_ratio"]
                            }
                        results.append(record)
                    except Exception as e:
                        print(f"\nエラー ({ind}): {e}")
    
    print("\n\n✅ 分析完了。結果をまとめます...")
    
    df_results = pd.DataFrame(results)
    
    # CSVに保存
    save_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'yukizou', 'logs')
    os.makedirs(save_dir, exist_ok=True)
    save_path = os.path.join(save_dir, f'matrix_results_final_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv')
    df_results.to_csv(save_path, index=False, encoding='utf-8-sig')
    
    # 上位PFのみを表示 (トップ20)
    print("\n" + "="*80)
    print("🏆 プロフィットファクター (PF) 上位 20 パターン")
    print("="*80)
    top_pf = df_results[df_results['総取引数'] >= 10].sort_values('PF', ascending=False).head(20)
    print(top_pf.to_string(index=False))
    
    print(f"\n💾 全結果はここに保存されました: {save_path}")
    
    print("\n\n✅ 全評価完了！")
    
    df_results = pd.DataFrame(results)
    
    # ターミナルへ綺麗に出力
    pd.options.display.max_rows = None
    pd.options.display.width = 1000
    pd.options.display.max_columns = None
    
    print("\n" + "="*80)
    print("📊 マトリックスバックテスト結果まとめ")
    print("="*80)
    print(df_results.to_string(index=False))
    
    # CSVに保存
    save_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'backtest_results')
    os.makedirs(save_dir, exist_ok=True)
    save_path = os.path.join(save_dir, f'matrix_results_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv')
    df_results.to_csv(save_path, index=False, encoding='utf-8-sig')
    print(f"\n💾 結果をCSVに保存しました: {save_path}")

if __name__ == "__main__":
    main()
