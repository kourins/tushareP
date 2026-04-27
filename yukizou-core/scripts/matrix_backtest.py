#!/usr/bin/env python3
"""
戦略共通 超高速マトリックス・バックテスト
あらゆる戦略 (V1, V2, V3) で出力されるシグナルを使い、
DuckDBを用いた超高速なクロス集計損益計算を実行します。
"""
import sys
import os
import argparse
import pandas as pd
import duckdb
from datetime import datetime

# sys.path に yukizou-core を追加
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(current_dir)
sys.path.append(project_root)

from src.engine.pipeline import Pipeline
from src.utils.logger import logger

def main():
    parser = argparse.ArgumentParser(description="Universal Matrix Backtester")
    parser.add_argument("--strategy", type=str, required=True, help="Strategy Name (e.g., ANOMALY_REVERSAL_V3)")
    parser.add_argument("--db", type=str, default="../shared_data/raw.duckdb", help="Path to raw duckdb")
    args = parser.parse_args()

    print(f"=== 🚀 戦略汎用 超高速マトリックス・バックテスト ({args.strategy}) ===")
    
    # 1. Pipeline を経由して動的に全期間の推論結果を取得
    db_path = os.path.abspath(os.path.join(project_root, args.db))
    strategy_dir = os.path.join(project_root, "strategies", args.strategy)
    
    if not os.path.exists(strategy_dir):
        print(f"❌ Error: 戦略が見つかりません: {strategy_dir}")
        sys.exit(1)

    print("\n[Phase 1/2] 最新のモデルを使って全期間シグナルを生成中 (動的予測)...")
    
    pipeline = Pipeline(
        db_path=os.path.join(strategy_dir, "db", "strategyDB.duckdb"),
        strategy_dir=strategy_dir,
        raw_db_path=db_path
    )
    
    pkg = pipeline._load_strategy_package(args.strategy)
    detector_cls = pipeline._load_detector_class(pkg.logic_path)
    detector = detector_cls(pkg.config)
    
    # 全期間抽出用 SQL
    sql = detector.build_extraction_sql("v_features_all")
    print("  データのロード中...")
    df = pipeline.data_source.execute_sql(sql)
    
    if df is None or df.empty:
        print("❌ Error: データが抽出できませんでした。dbInit が行われているか確認してください。")
        sys.exit(1)
        
    df = detector.preprocess(df)
    
    try:
        model_path = pipeline._resolve_model_path(detector, 'predict', None)
        detector.load_model(model_path)
        print(f"  利用モデル: {os.path.basename(model_path)}")
    except Exception as e:
        print(f"⚠️ Warning: モデルの読み込みに失敗または不要なモデルです: {e}")
        # ルールベースなどの場合 load_model がパスされるため続行
    
    print("  推論 (Predict) 実行中...")
    # 大規模なデータの場合一括だと思いかもしれないが、通常は数十万行程度
    result_df = detector.predict(df)
    result_df = detector.postprocess(result_df)
    
    print(f"✅ 生成完了: {len(result_df)}行 のスコア済みデータ")
    
    # シグナルが出ているものだけ抽出
    if 'signal' not in result_df.columns:
        print("❌ Error: 'signal' カラムが推論結果に含まれていません。")
        sys.exit(1)
        
    signals_df = result_df[result_df['signal'] != '⚪️ NORMAL'].copy()
    print(f"  発見されたシグナル件数: {len(signals_df)}")
    
    if signals_df.empty:
        print("  シグナルがありませんでした。処理を終了します。")
        sys.exit(0)

    print("\n[Phase 2/2] DuckDB SQLで一括マトリックス集計を実行中...")
    
    # 2. DuckDBによる高速評価
    con = duckdb.connect(db_path, read_only=True)
    
    # カレンダーの準備 (trade_calが無い場合は daily テーブルから営業日を抽出して疑似カレンダーを作成)
    con.execute("""
        CREATE TEMP TABLE cal AS 
        SELECT trade_date, ROW_NUMBER() OVER(ORDER BY trade_date) as t_idx 
        FROM (SELECT DISTINCT trade_date FROM daily)
    """)
    
    # シグナルテーブルの登録
    con.register('temp_signals', signals_df)
    
    exit_days_list = [5, 10, 20]
    all_results = []
    
    for ed in exit_days_list:
        query = f"""
            WITH sb AS (
                SELECT ts_code, MAX(industry) as industry FROM stock_basic GROUP BY ts_code
            ),
            Trades AS (
                SELECT 
                    s.signal, sb.industry, b.total_mv,
                    entry.close AS entry_price,
                    exit.close  AS exit_price,
                    (exit.close - entry.close) / entry.close AS long_return,
                    (entry.close - exit.close) / entry.close AS short_return
                FROM temp_signals s
                JOIN basic b ON s.ts_code = b.ts_code AND s.trade_date = b.trade_date
                JOIN sb ON s.ts_code = sb.ts_code
                JOIN daily entry ON s.ts_code = entry.ts_code AND entry.trade_date = s.trade_date
                JOIN cal c_entry ON s.trade_date = c_entry.trade_date
                JOIN cal c_exit ON c_exit.t_idx = c_entry.t_idx + {ed}
                JOIN daily exit ON s.ts_code = exit.ts_code AND exit.trade_date = c_exit.trade_date
            )
            SELECT 
                signal AS "戦略",
                industry AS "業種",
                CASE 
                    WHEN total_mv >= 10000000 THEN '1000億元以上'
                    WHEN total_mv >= 1000000 THEN '100億〜999億'
                    ELSE '10億〜99億' 
                END AS "時価総額",
                {ed} AS "保留期間",
                COUNT(*) AS "総取引数",
                
                '買' AS "買方向",
                ROUND(SUM(CASE WHEN long_return > 0 THEN 1 ELSE 0 END) * 100.0 / NULLIF(COUNT(*), 0), 2) AS "買_勝率(%)",
                ROUND(AVG(long_return) * 100.0, 2) AS "買_平均リターン(%)",
                ROUND(
                    SUM(CASE WHEN long_return > 0 THEN long_return ELSE 0 END) / 
                    NULLIF(ABS(SUM(CASE WHEN long_return < 0 THEN long_return ELSE 0 END)), 0)
                , 2) AS "買_PF",
                ROUND(MIN(long_return) * 100.0, 2) AS "買_最大DD(%)",

                '売' AS "売方向",
                ROUND(SUM(CASE WHEN short_return > 0 THEN 1 ELSE 0 END) * 100.0 / NULLIF(COUNT(*), 0), 2) AS "売_勝率(%)",
                ROUND(AVG(short_return) * 100.0, 2) AS "売_平均リターン(%)",
                ROUND(
                    SUM(CASE WHEN short_return > 0 THEN short_return ELSE 0 END) / 
                    NULLIF(ABS(SUM(CASE WHEN short_return < 0 THEN short_return ELSE 0 END)), 0)
                , 2) AS "売_PF",
                ROUND(MIN(short_return) * 100.0, 2) AS "売_最大DD(%)"
            FROM Trades
            GROUP BY signal, industry, "時価総額"
        """
        
        try:
            df_res = con.execute(query).df()
            all_results.append(df_res)
        except Exception as e:
            print(f"エラー発生: {e}")

    if not all_results:
        print("集計結果が空です。")
        sys.exit(1)

    final_df = pd.concat(all_results, ignore_index=True)
    # 並び替えとフォーマット
    final_df.sort_values(by=['戦略', '保留期間', '時価総額'], inplace=True)

    print("\n✅ 分析完了。")
    print("\n" + "="*80)
    print("🏆 プロフィットファクター (PF) 上位 20 パターン (取引数10回以上)")
    print("="*80)
    
    top_pf = final_df[final_df['総取引数'] >= 10].copy()
    if top_pf.empty:
        print("条件を満たすトップデータがありません。(取引数が少ない可能性があります)")
    else:
        top_pf['Max_PF'] = top_pf[['買_PF', '売_PF']].max(axis=1)
        top_pf = top_pf.sort_values('Max_PF', ascending=False).head(20).drop(columns=['Max_PF'])
        print(top_pf.to_string(index=False))
        
    save_dir = os.path.join(project_root, "results", "backtests")
    os.makedirs(save_dir, exist_ok=True)
    save_path = os.path.join(save_dir, f'matrix_{args.strategy}_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv')
    final_df.to_csv(save_path, index=False, encoding='utf-8-sig')
    
    print(f"\n💾 全結果はここに保存されました: {save_path}")
    print("\n✅ 全評価完了！")

if __name__ == "__main__":
    main()
