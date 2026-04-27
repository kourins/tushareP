"""
market-base / manage.py
=======================
データ収集・分析パイプラインの統合CLI

[基本フロー]
  1. python manage.py batch daily     # Tushareから生データを取得 (raw.duckdb)
  2. python manage.py analysis daily  # 分析・View作成を一括実行 (analysis.duckdb)

---
Usage:
  [1. データ収集 (Batch)]
    python manage.py batch daily          # 最新日(本日分)のデータを差分更新
    python manage.py batch archive        # 過去10年分の株価・需給データを全量取得
    python manage.py batch archive_fina   # 過去10年分の財務・業績データを全量取得
    python manage.py batch holders        # 機関投資家・大株主情報の取得

  [2. データ変換・分析 (Analysis)]
    python manage.py analysis daily       # データの同期とView/Table作成 (一括実行)
    
    python manage.py analysis sync        # view_config.jsonに基づく全View/Table作成
    python manage.py analysis screening   # スクリーニングエンジンのテスト実行

  [3. 監視・復旧 (Audit & System)]
    python manage.py audit all            # スキーマ・データの整合性チェック
    python manage.py batch recover        # 欠落データの自動修復
    python manage.py distribution         # 外部(Server/Insight等)へのDB配信
    python manage.py deploy               # 本番環境デプロイ
"""
import argparse
import subprocess
import sys
import os
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="market-base Management Tool")
    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # Batch Job
    batch_parser = subparsers.add_parser("batch", help="Run Batch Job")
    batch_parser.add_argument(
        "mode", nargs="?", default="daily",
        choices=["daily", "archive", "archive_fina", "holders", "recover"],
        help="Job mode"
    )
    batch_parser.add_argument("--start", type=str, help="Start date (YYYYMMDD)")
    batch_parser.add_argument("--end",   type=str, help="End date   (YYYYMMDD)")

    # Analysis Job
    analysis_parser = subparsers.add_parser("analysis", help="Run Analysis Job")
    analysis_parser.add_argument(
        "mode", nargs="?", default="daily",
        choices=["daily", "sync", "screening"],
        help="Analysis mode"
    )
    analysis_parser.add_argument("target", nargs="?", default=None)

    # Distribution Job
    dist_parser = subparsers.add_parser("distribution", help="Distribute data to target folders")
    dist_parser.add_argument("target", nargs="?", default="all", choices=["local", "server", "all"], help="Distribution target")

    # Deploy Job
    deploy_parser = subparsers.add_parser("deploy", help="Deploy Docker containers to server")

    # Audit Job
    audit_parser = subparsers.add_parser("audit", help="Run Data & Schema Audit")
    audit_parser.add_argument(
        "mode", nargs="?", default="all",
        choices=["schema", "data", "all"],
        help="Audit mode"
    )

    args = parser.parse_args()

    project_root = Path(__file__).resolve().parent
    env = os.environ.copy()
    env["PYTHONPATH"] = str(project_root)

    if args.command == "batch":
        print(f"Running Batch Job (Mode: {args.mode})...")
        cmd = [sys.executable, "src/batch/jobs.py", args.mode]
        if args.start:
            cmd += ["--start", args.start]
        if args.end:
            cmd += ["--end", args.end]
        subprocess.run(cmd, cwd=project_root, env=env)

    elif args.command == "analysis":
        print(f"Running Analysis Job (Mode: {args.mode})...")
        mode_map = {
            "sync":        "src/analysis/raw_sync.py",
            "screening":   "src/analysis/screening_engine.py",
        }

        if args.mode == "daily":
            print("Running Analysis Daily (Sync & View Build)...")
            modes_to_run = ["sync"]
            for m in modes_to_run:
                print(f"\n=== Running Analysis: {m} ===")
                cmd = [sys.executable, mode_map[m]]
                subprocess.run(cmd, cwd=project_root, env=env)

        elif args.mode in mode_map:
            cmd = [sys.executable, mode_map[args.mode]]
            # screeningモードの場合は追加引数を渡す
            if args.mode == "screening" and args.target:
                cmd += [args.target]
            subprocess.run(cmd, cwd=project_root, env=env)
        else:
            print(f"Unknown analysis mode: {args.mode}")

    elif args.command == "distribution":
        print(f"Running Distribution Job (Target: {args.target})...")
        cmd = [sys.executable, "src/utils/distributor.py", args.target]
        subprocess.run(cmd, cwd=project_root, env=env)

    elif args.command == "deploy":
        print("Running Docker Deploy Job...")
        cmd = [sys.executable, "src/utils/docker_deployer.py"]
        subprocess.run(cmd, cwd=project_root, env=env)

    elif args.command == "audit":
        print(f"Running Audit Job (Mode: {args.mode})...")
        if args.mode in ["schema", "all"]:
            subprocess.run([sys.executable, "src/audit/schema_auditor.py"], cwd=project_root, env=env)
        if args.mode in ["data", "all"]:
            subprocess.run([sys.executable, "src/audit/data_auditor.py"], cwd=project_root, env=env)

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
