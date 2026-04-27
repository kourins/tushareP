import os
import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union
import yaml

# Base Client の読み込み
from src.core.deepseek_client import DeepSeekClient
from src.core.gemini_client import GeminiClient
from src.core.ollama_client import OllamaClient
from src.core.data_adapter import DataAdapter
from src.core.base_ai_client import BaseAIClient

logger = logging.getLogger(__name__)


class BatchStats:
    """バッチ処理の統計情報を保持するクラス"""
    def __init__(self, total: int):
        self.total = total
        self.done = 0
        self.skipped = 0
        self.failed = 0
        self.no_data = 0
        self.start_time = time.time()

    @property
    def processed(self) -> int:
        return self.done + self.skipped + self.failed + self.no_data

    @property
    def elapsed_sec(self) -> float:
        return time.time() - self.start_time

    @property
    def eta_sec(self) -> Optional[float]:
        if self.processed == 0:
            return None
        rate = self.processed / self.elapsed_sec
        remaining = self.total - self.processed
        return remaining / rate if rate > 0 else None

    def _fmt_duration(self, sec: Optional[float]) -> str:
        if sec is None:
            return "--:--:--"
        h = int(sec // 3600)
        m = int((sec % 3600) // 60)
        s = int(sec % 60)
        return f"{h:02d}:{m:02d}:{s:02d}"

    def progress_line(self) -> str:
        pct = self.processed / self.total * 100 if self.total > 0 else 0
        eta = self._fmt_duration(self.eta_sec)
        elapsed = self._fmt_duration(self.elapsed_sec)
        return (
            f"[{self.processed}/{self.total}] {pct:.1f}% | "
            f"✓{self.done} skip{self.skipped} ✗{self.failed} nodata{self.no_data} | "
            f"elapsed {elapsed} | ETA {eta}"
        )

    def summary(self, model_id: str) -> str:
        lines = [
            f"",
            f"{'='*60}",
            f"  Batch完了: モデル [{model_id}]",
            f"{'='*60}",
            f"  対象銘柄数:    {self.total:>6}",
            f"  成功 (保存):   {self.done:>6}",
            f"  スキップ:      {self.skipped:>6}  (既存ファイル)",
            f"  データなし:    {self.no_data:>6}",
            f"  失敗:          {self.failed:>6}",
            f"  合計経過時間:  {self._fmt_duration(self.elapsed_sec)}",
            f"{'='*60}",
        ]
        return "\n".join(lines)


class AIAnalyzer:
    """
    DuckDBから財務データを取得し、yaml設定に従って
    複数のLLMモデルへ分析リクエストを送信・JSON保存する。

    全銘柄バッチ処理:
        - モデル1台につき全銘柄を処理後、次のモデルへ (ローカルGPU競合防止)
        - 並列ワーカー数は workers パラメーターで制御 (並列の場合 GPU競合に注意)
        - 既に結果ファイルが存在する銘柄はスキップ (途中再開が可能)
        - --force 指定時は既存ファイルを上書き
    """

    def __init__(self, db_path: Union[str, Path]):
        self.project_root = Path(__file__).resolve().parent.parent.parent
        self.output_dir = self.project_root.parent / "shared_data" / "analysis"
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # DB DataAdapterの初期化
        self.data_adapter = DataAdapter(db_path)

        # モデル設定の読み込み
        self.config_path = self.project_root.parent / "shared_config" / "llm_models.yaml"
        self.models = self._load_model_config()

        # プロンプトの読み込み
        self.prompt_id = "financial_analysis"
        self.prompt_path = (
            self.project_root.parent / "shared_config" / "prompts" / f"{self.prompt_id}.md"
        )
        self.system_prompt = self._load_prompt()

        self.model_filter: Optional[List[str]] = None
        self.force_reanalyze: bool = False
        self.workers: int = 1  # デフォルト1 (ローカルLLMはシリアルが安全)
        self.progress_interval: int = 10  # N銘柄ごとに進捗を表示

    # ------------------------------------------------------------------
    # セッター
    # ------------------------------------------------------------------
    def set_model_filter(self, filter_list: List[str]) -> None:
        """モデルIDやグループ名(local/cloud)のフィルターをセット"""
        self.model_filter = filter_list

    # ------------------------------------------------------------------
    # 設定・プロンプト読み込み
    # ------------------------------------------------------------------
    def _load_model_config(self) -> Dict:
        if not self.config_path.exists():
            logger.warning(f"Config file not found: {self.config_path}. Using empty models list.")
            return {"cloud_models": [], "local_models": []}
        with open(self.config_path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)

    def _load_prompt(self) -> str:
        if not self.prompt_path.exists():
            logger.warning(f"Prompt file not found: {self.prompt_path}")
            return "Please act as a financial expert to analyze the provided data."
        with open(self.prompt_path, "r", encoding="utf-8") as f:
            return f.read()

    # ------------------------------------------------------------------
    # クライアント生成
    # ------------------------------------------------------------------
    def _create_client(self, model_config: Dict) -> Optional[BaseAIClient]:
        """設定情報から対応するクライアントインスタンスを生成"""
        provider = model_config.get("provider", "").lower()

        if provider == "deepseek":
            key_path = self.project_root.parent / "shared_config" / "key" / "deepseek_api_key.json"
            key = None
            if key_path.exists():
                with open(key_path, "r", encoding="utf-8") as f:
                    key = json.load(f).get("api_key")
            return DeepSeekClient(api_key=key) if key else None

        elif provider == "gemini":
            key_path = self.project_root.parent / "shared_config" / "key" / "gemini_api_key.json"
            key = None
            if key_path.exists():
                with open(key_path, "r", encoding="utf-8") as f:
                    key = json.load(f).get("api_key")
            return GeminiClient(api_key=key) if key else None

        elif provider == "ollama":
            # 優先順位: 1.環境変数(OLLAMA_API_URL) > 2.YAML設定(api_url) > 3.デフォルト(localhost)
            import os
            env_url = os.environ.get("OLLAMA_API_URL")
            api_url = env_url if env_url else model_config.get("api_url", "http://localhost:11434")
            
            model_name = model_config.get("model_name", "llama3")
            return OllamaClient(api_url=api_url, model_name=model_name)

        return None

    # ------------------------------------------------------------------
    # 公開インターフェース
    # ------------------------------------------------------------------
    def run(self, symbol: str) -> None:
        """単一銘柄のAI分析を実行する"""
        self.run_batch([symbol])

    def run_batch(self, symbols: List[str]) -> None:
        """
        複数銘柄に対して、モデル毎に全銘柄を処理する。

        - ローカルLLMのGPU競合防止のため「モデル1 → 全銘柄 → 完了 → モデル2」の順に処理
        - workers > 1 の場合はスレッドプールで並列処理 (クラウドAPIに有効)
        """
        all_models = self.models.get("cloud_models", []) + self.models.get("local_models", [])

        active_models: List[Dict] = []
        if self.model_filter:
            for m in all_models:
                m_id = m.get("id", "")
                group = "cloud" if m in self.models.get("cloud_models", []) else "local"

                # モデルIDで直接指定された場合 → enabled に関わらず追加 (意図的な上書き)
                if m_id in self.model_filter:
                    active_models.append(m)
                # グループ ("local"/"cloud") で指定された場合 → enabled: true のみ対象
                elif group in self.model_filter and m.get("enabled", False):
                    active_models.append(m)
        else:
            active_models = [m for m in all_models if m.get("enabled", False)]

        if not active_models:
            logger.warning("No active LLM models configured in llm_models.yaml.")
            return

        for m_config in active_models:
            model_id = m_config.get("id", "unknown")
            self._run_model_batch(symbols, m_config, model_id)

    def _run_model_batch(
        self, symbols: List[str], m_config: Dict, model_id: str
    ) -> None:
        """1モデルに対して全銘柄のバッチ処理を実行する"""
        total = len(symbols)
        stats = BatchStats(total)

        logger.info(f"{'='*60}")
        logger.info(f"  モデル [{model_id}] で {total} 銘柄を処理開始")
        logger.info(f"  並列ワーカー数: {self.workers}")
        logger.info(f"  強制再分析:     {self.force_reanalyze}")
        logger.info(f"{'='*60}")

        client = self._create_client(m_config)
        if not client:
            logger.error(f"Failed to initialize client for {model_id}. Skipping.")
            return

        if self.workers <= 1:
            # シリアル処理 (ローカルLLM推奨)
            for i, symbol in enumerate(symbols, 1):
                result_type = self._analyze_symbol_with_client(symbol, client, model_id)
                self._update_stats(stats, result_type)

                if i % self.progress_interval == 0 or i == total:
                    logger.info(stats.progress_line())
        else:
            # 並列処理 (クラウドAPIや複数GPU環境向け)
            with ThreadPoolExecutor(max_workers=self.workers) as executor:
                futures = {
                    executor.submit(self._analyze_symbol_with_client, sym, client, model_id): sym
                    for sym in symbols
                }
                for future in as_completed(futures):
                    sym = futures[future]
                    try:
                        result_type = future.result()
                    except Exception as e:
                        logger.error(f"Unexpected error for {sym}: {e}")
                        result_type = "failed"
                    self._update_stats(stats, result_type)

                    if stats.processed % self.progress_interval == 0 or stats.processed == total:
                        logger.info(stats.progress_line())

        print(stats.summary(model_id))

    def _update_stats(self, stats: BatchStats, result_type: str) -> None:
        if result_type == "done":
            stats.done += 1
        elif result_type == "skipped":
            stats.skipped += 1
        elif result_type == "no_data":
            stats.no_data += 1
        else:
            stats.failed += 1

    # ------------------------------------------------------------------
    # 単一銘柄の分析
    # ------------------------------------------------------------------
    def _analyze_symbol_with_client(
        self, symbol: str, client: BaseAIClient, model_id: str
    ) -> str:
        """
        1銘柄を分析して結果をファイルに保存する。
        戻り値: "done" | "skipped" | "no_data" | "failed"
        """
        # DBからデータを取得
        fina_data = self.data_adapter.get_financial_data(symbol)
        if not fina_data:
            logger.debug(f"Skipping {symbol}: No data in DuckDB.")
            return "no_data"

        user_content = json.dumps([fina_data], ensure_ascii=False)

        # 保存先ディレクトリと出力ファイルパス
        symbol_dir = self.output_dir / symbol
        symbol_dir.mkdir(parents=True, exist_ok=True)
        output_file = symbol_dir / f"ai_{model_id}_{self.prompt_id}.json"

        # スキップ判定
        if output_file.exists() and not self.force_reanalyze:
            logger.debug(f"Skipping {symbol} [{model_id}]: already exists.")
            return "skipped"

        logger.info(f"Analyzing {symbol} via [{model_id}] ...")

        try:
            results = client.get_analysis_sync(self.system_prompt, user_content)
            if not results:
                logger.error(f"[{model_id}] empty results for {symbol}.")
                return "failed"

            res_item = results[0]

            with open(output_file, "w", encoding="utf-8") as f:
                json.dump(res_item, f, indent=4, ensure_ascii=False)
            logger.info(f"  Saved: {output_file.name} ({symbol})")
            return "done"

        except Exception as e:
            logger.error(f"Analysis failed: {symbol} via [{model_id}]: {e}")
            return "failed"
