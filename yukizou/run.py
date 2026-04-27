"""
yukizou / run.py
================
AI財務分析エンジン エントリーポイント

Usage:
    python run.py 600519.SH                              # 特定銘柄
    python run.py 600519.SH 601899.SH                   # 複数銘柄
    python run.py all                                    # 全銘柄 (ローカルLLMで直列)
    python run.py all --workers 3                        # 全銘柄を3並列 (クラウドAPI向け)
    python run.py all --limit 100                        # 最初の100銘柄のみ
    python run.py all --offset 500 --limit 100          # 500番目から100銘柄
    python run.py all --models qwen2.5-7b               # モデル指定
    python run.py all --force                            # 既存ファイルも強制再分析
    python run.py summary                               # サマリー/ランキング生成
    python run.py --list-models                         # 利用可能モデルを表示
"""
import sys
from pathlib import Path
import argparse
import logging
import yaml

from src.ai.ai_analyzer import AIAnalyzer


def _load_llm_config() -> dict:
    """shared_config/llm_models.yaml を読み込む"""
    config_path = Path(__file__).resolve().parent.parent / "shared_config" / "llm_models.yaml"
    if not config_path.exists():
        return {"cloud_models": [], "local_models": []}
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _cmd_list_models():
    """
    --list-models: llm_models.yaml の設定と、各ローカルOllamaサーバーの
    実際の利用可能モデルを表示する。
    """
    from src.core.ollama_client import OllamaClient

    config = _load_llm_config()

    print("=" * 60)
    print("  yukizou 利用可能モデル一覧 (llm_models.yaml)")
    print("=" * 60)

    for group_key, group_label in [
        ("cloud_models", "☁  クラウドモデル"),
        ("local_models", "🖥  ローカルモデル (Ollama)"),
    ]:
        models = config.get(group_key, [])
        if not models:
            continue
        print(f"\n{group_label}")
        print("-" * 60)
        for m in models:
            mark = "✓" if m.get("enabled") else " "
            print(
                f"  [{mark}] id={m.get('id'):<25} "
                f"provider={m.get('provider'):<10} "
                f"model={m.get('model_name', '-')}"
            )
            print(f"       {m.get('description', '')}")

    # Ollamaサーバーへの実際の疎通確認
    import os
    env_url = os.environ.get("OLLAMA_API_URL")
    
    ollama_urls = {
        m["api_url"]
        for m in config.get("local_models", [])
        if m.get("provider") == "ollama" and m.get("api_url")
    }
    
    # 環境変数が設定されている場合はそれを最優先で追加
    if env_url:
        ollama_urls.add(env_url)

    if ollama_urls:
        print("\n" + "=" * 60)
        print("  Ollamaサーバー 実際の利用可能モデル")
        print("=" * 60)
        for url in sorted(ollama_urls):
            print(f"\n  📡 {url}")
            available = OllamaClient.list_available_models(url)
            if available:
                for name in available:
                    print(f"     - {name}")
            else:
                print("     (取得失敗 / サーバー未起動の可能性があります)")
    print()


def main():
    # ロギング設定 (INFOレベル以上を端末に表示)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
        datefmt="%H:%M:%S",
    )

    parser = argparse.ArgumentParser(
        description="yukizou - AI財務分析エンジン",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
例:
  python run.py 600519.SH                        銘柄を1件分析
  python run.py all                              全銘柄を分析 (ローカルLLM/直列)
  python run.py all --workers 3                  3並列で全銘柄を分析 (クラウドAPI向け)
  python run.py all --limit 100                  先頭100銘柄のみ処理
  python run.py all --offset 500 --limit 100     500番目から100銘柄を処理
  python run.py all --models qwen2.5-7b           モデルを指定して全銘柄
  python run.py all --force                       既分析済みも強制上書き
  python run.py summary                           サマリー/ランキング生成
  python run.py --list-models                     使用可能なモデルを表示
        """,
    )

    parser.add_argument(
        "symbols",
        nargs="*",
        help="分析対象銘柄コード (複数可)、'all'、または 'summary'",
    )
    parser.add_argument(
        "--models",
        type=str,
        help="使用モデルをカンマ区切りで指定 (例: 'qwen2.5-7b', 'local', 'cloud')",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=1,
        metavar="N",
        help="並列ワーカー数 (デフォルト: 1 / ローカルLLMは1推奨、クラウドAPIは3〜5程度)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        metavar="N",
        help="処理する最大銘柄数 (省略時は全件)",
    )
    parser.add_argument(
        "--offset",
        type=int,
        default=0,
        metavar="N",
        help="処理開始位置 (デフォルト: 0 / --limitと組み合わせてページング)",
    )
    parser.add_argument(
        "--list-models",
        action="store_true",
        help="利用可能なモデルの一覧を表示して終了",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="既に結果ファイルが存在する銘柄も再分析する",
    )
    parser.add_argument(
        "--progress-interval",
        type=int,
        default=10,
        metavar="N",
        help="N銘柄ごとに進捗を表示 (デフォルト: 10)",
    )

    args = parser.parse_args()

    # --list-models
    if args.list_models:
        _cmd_list_models()
        sys.exit(0)

    # symbols が未指定
    if not args.symbols:
        parser.print_help()
        sys.exit(1)

    symbols = args.symbols

    # 'summary'
    if symbols[0] == "summary":
        from src.ai.ai_summary_aggregator import AISummaryAggregator
        print("INFO: サマリー/ランキング生成を開始します...")
        aggregator = AISummaryAggregator()
        aggregator.run()
        sys.exit(0)

    # DB パス
    project_root = Path(__file__).resolve().parent
    db_path = project_root.parent / "shared_data" / "analysis.duckdb"

    if not db_path.exists():
        print(f"ERROR: analysis.duckdb が見つかりません: {db_path}")
        sys.exit(1)

    analyzer = AIAnalyzer(db_path)

    # オプション反映
    analyzer.force_reanalyze = args.force
    analyzer.workers = args.workers
    analyzer.progress_interval = args.progress_interval

    models_to_use = None

    # 'all' 指定
    if "all" in symbols:
        all_symbols = analyzer.data_adapter.get_all_symbols()
        total_in_db = len(all_symbols)

        # --offset / --limit でスライス
        start = args.offset
        end = start + args.limit if args.limit else len(all_symbols)
        symbols = all_symbols[start:end]

        print(f"DB内総銘柄数:   {total_in_db}")
        print(f"処理対象範囲:   [{start}:{end}]  ({len(symbols)} 銘柄)")

        if not symbols:
            print("ERROR: 対象銘柄が0件です。--offset / --limit を確認してください。")
            sys.exit(1)

        # --models 指定がある場合のみフィルターをセット
        # 未指定の場合は llm_models.yaml の enabled: true のモデルを自動選択
        if args.models:
            models_to_use = [m.strip() for m in args.models.split(",")]
        else:
            print("INFO: --models 未指定のため、llm_models.yaml の enabled: true モデルで実行します。")

    elif args.models:
        models_to_use = [m.strip() for m in args.models.split(",")]

    # 情報表示
    print(f"\nAI分析を開始します...")
    print(f"データパス (DuckDB):  {db_path}")
    print(f"対象銘柄数:           {len(symbols)}")
    print(f"並列ワーカー数:       {args.workers}")
    if args.force:
        print(f"モード:               強制再分析 (既存ファイル上書き)")
    if models_to_use:
        print(f"モデルフィルター:     {models_to_use}")
    print()

    if models_to_use:
        analyzer.set_model_filter(models_to_use)

    analyzer.run_batch(symbols)


if __name__ == "__main__":
    main()
