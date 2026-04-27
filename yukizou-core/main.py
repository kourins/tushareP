"""
yukizou-core: AI 市場歪み検知エンジン コマンド一覧

1. データベース初期化 (dbInit)
   ストラテジー固有の抽出Viewやテーブルを構築します。
   python3 main.py dbInit --strategy ANOMALY_REVERSAL_V1

2. モデル学習 (Train)
   指定期間のデータを用いて、異常検知（Isolation Forest）と分類（K-Means）モデルを学習します。
   python3 main.py run --strategy ANOMALY_REVERSAL_V1 --mode train --start-date 20240101 --end-date 20240331

3. 異常検知・推論 (Predict)
   特定の日付に対してモデルを適用し、異常スコアとクラスタラベルを生成します。
   python3 main.py run --strategy ANOMALY_REVERSAL_V1 --mode predict --date 20260304

   主なオプション:
   --mversion {N} : 指定したバージョン (_vN.model) を使用（推論時）。未指定時は最新を使用。
   --db {path}    : 共有 raw データベースのパスを指定。
"""
import argparse
import os
import sys
from src.engine.pipeline_factory import PipelineFactory
from src.utils.strategy_view import StrategyViewManager
from src.utils.logger import logger


def cmd_run(args):
    """ストラテジーを実行（run / train / predict）"""
    strategy_dir = os.path.join("strategies", args.strategy)
    db_path = os.path.join(strategy_dir, "db/strategyDB.duckdb")
    raw_db_path = os.path.abspath(args.db)

    if not os.path.exists(db_path):
        logger.error(f"Strategy database not found at: {db_path}. Run 'dbInit' first.")
        sys.exit(1)

    if not os.path.exists(raw_db_path):
        logger.error(f"Raw database not found at: {raw_db_path}")
        sys.exit(1)

    pipeline = PipelineFactory.create_for_strategy(
        args.strategy, 
        db_path=db_path, 
        raw_db_path=raw_db_path
    )

    try:
        summary = pipeline.run(
            args.strategy,
            mode=args.mode,
            target_date=args.date,
            start_date=args.start_date,
            end_date=args.end_date,
            model_version=args.mversion
        )
        if summary:
            print("\n" + "=" * 50)
            print(f"  Execution Summary: {args.strategy} [Mode: {args.mode}]")
            print(f"  Date range: {summary.target_date}")
            print(f"  Total Stocks processed: {summary.total_count}")
            print(f"  Signals Found:")
            for label, count in summary.signal_counts.items():
                print(f"    - {label}: {count}")
            if summary.validation_error_count > 0:
                print(f"  ⚠ Validation Errors: {summary.validation_error_count}")
            print(f"  Result Saved: {summary.output_path}")
            print("=" * 50 + "\n")
        else:
            logger.info("Pipeline executed successfully (no result summary returned for this mode).")
    except Exception as e:
        logger.exception(f"An error occurred during pipeline execution: {e}")
        sys.exit(1)


def cmd_db_init(args):
    """ストラテジー固有の strategyDB.duckdb を初期化"""
    strategy_dir = os.path.join("strategies", args.strategy)
    if not os.path.isdir(strategy_dir):
        logger.error(f"Strategy directory not found: {strategy_dir}")
        sys.exit(1)

    db_path = os.path.abspath(args.db)
    if not os.path.exists(db_path):
        logger.error(f"Raw database not found at: {db_path}")
        sys.exit(1)

    manager = StrategyViewManager()
    result = manager.init_strategy_db(
        strategy_dir=strategy_dir,
        raw_db_path=db_path
    )

    if result["status"] == "skipped":
        logger.info(f"Skipped: {result.get('reason', 'no config')}")
    elif result["status"] == "done":
        stats = result["stats"]
        print("\n" + "=" * 50)
        print(f"  strategyDB Init Complete: {args.strategy}")
        print(f"  DB Location: {result['db_path']}")
        print(f"  Tables Created: {stats['tables_created']}")
        print(f"  Views Created:  {stats['views_created']}")
        print(f"  Errors:         {stats['errors']}")
        print("=" * 50 + "\n")
        if stats["errors"] > 0:
            sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="yukizou-core: AI Anomaly Detection Engine"
    )
    parser.add_argument(
        "command", choices=["run", "dbInit"],
        help="Command to execute: run (strategy), dbInit (strategyDB)"
    )
    parser.add_argument(
        "--strategy", required=True,
        help="Strategy name (e.g., ANOMALY_REVERSAL_V1)"
    )
    parser.add_argument(
        "--mode", choices=["train", "predict"],
        default="train",
        help="Execution mode (default: train)"
    )
    parser.add_argument(
        "--date", type=int,
        help="Target date (YYYYMMDD) for 'run --mode predict'"
    )
    parser.add_argument(
        "--start-date", type=int,
        help="Start date (YYYYMMDD) for 'run --mode train'"
    )
    parser.add_argument(
        "--end-date", type=int,
        help="End date (YYYYMMDD) for 'run --mode train'"
    )
    parser.add_argument(
        "--db", default="../shared_data/raw.duckdb",
        help="Path to raw DuckDB file (default: ../shared_data/raw.duckdb)"
    )
    parser.add_argument(
        "--mversion", type=int,
        help="Explicit model version to use (e.g., 2 for _v2.model)"
    )

    args = parser.parse_args()

    if args.command == "run":
        cmd_run(args)
    elif args.command == "dbInit":
        cmd_db_init(args)


if __name__ == "__main__":
    main()
