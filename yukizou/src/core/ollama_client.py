import logging
import time
from typing import List, Dict
import asyncio
import requests
import json
from urllib.parse import urljoin

from src.core.base_ai_client import BaseAIClient

logger = logging.getLogger(__name__)

class OllamaClient(BaseAIClient):
    """
    ローカルのOllamaサーバーと通信するクライアント。

    Ollamaは2種類のエンドポイントをサポートしている:
      - /api/chat     : OpenAI互換の messages 形式 (system + user メッセージ / JSON出力安定)
      - /api/generate : 単一プロンプト形式 (フォールバック用)

    デフォルトは /api/chat を使用する。
    """
    def __init__(
        self,
        api_url: str = "http://localhost:11434",
        model_name: str = "qwen2.5:32b",
        timeout: int = 600,
        max_retries: int = 2,
    ):
        # OllamaはAPIキー不要のため空文字列を渡す
        super().__init__(api_key="")
        self.api_url = api_url.rstrip("/")
        self.model_name = model_name
        self.timeout = timeout
        self.max_retries = max_retries

        # エンドポイントURL
        self.chat_endpoint = f"{self.api_url}/api/chat"
        self.generate_endpoint = f"{self.api_url}/api/generate"

    # ------------------------------------------------------------------
    # 非同期インターフェース (BaseAIClient の抽象メソッド実装)
    # ------------------------------------------------------------------
    async def get_analysis_async(self, system_prompt: str, user_content: str) -> List[Dict]:
        """
        Ollama APIへの非同期リクエスト。
        同期処理をスレッドでラップして非同期化する。
        """
        return await asyncio.to_thread(self.get_analysis_sync, system_prompt, user_content)

    # ------------------------------------------------------------------
    # 同期インターフェース (BaseAIClient の抽象メソッド実装)
    # ------------------------------------------------------------------
    def get_analysis_sync(self, system_prompt: str, user_content: str) -> List[Dict]:
        """
        Ollama APIへの同期リクエスト。リトライ処理付き。
        まず /api/chat を試み、失敗した場合は /api/generate にフォールバックする。
        """
        last_error = None

        for attempt in range(1, self.max_retries + 1):
            try:
                logger.info(
                    f"[Ollama] Attempt {attempt}/{self.max_retries} | "
                    f"model={self.model_name} | url={self.api_url}"
                )
                return self._call_chat_endpoint(system_prompt, user_content)

            except requests.exceptions.Timeout as e:
                last_error = e
                logger.warning(
                    f"[Ollama] Timeout on attempt {attempt}/{self.max_retries}. "
                    f"Waiting 5s before retry..."
                )
                if attempt < self.max_retries:
                    time.sleep(5)

            except (requests.exceptions.RequestException, json.JSONDecodeError) as e:
                logger.warning(
                    f"[Ollama] /api/chat failed on attempt {attempt}: {e}. "
                    f"Trying /api/generate as fallback..."
                )
                try:
                    return self._call_generate_endpoint(system_prompt, user_content)
                except Exception as fallback_err:
                    last_error = fallback_err
                    logger.error(f"[Ollama] /api/generate fallback also failed: {fallback_err}")
                    if attempt < self.max_retries:
                        time.sleep(5)

            except Exception as e:
                last_error = e
                logger.error(f"[Ollama] Unexpected error on attempt {attempt}: {e}")
                if attempt < self.max_retries:
                    time.sleep(5)

        raise RuntimeError(
            f"[Ollama] All {self.max_retries} attempts failed. "
            f"Last error: {last_error}"
        )

    # ------------------------------------------------------------------
    # 内部実装: /api/chat エンドポイント (推奨 / OpenAI互換)
    # ------------------------------------------------------------------
    def _call_chat_endpoint(self, system_prompt: str, user_content: str) -> List[Dict]:
        """
        Ollama /api/chat エンドポイントを呼び出す。
        messages 形式で system + user を渡し、JSON出力を要求する。
        """
        payload = {
            "model": self.model_name,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user",   "content": user_content},
            ],
            "stream": False,
            "format": "json",   # JSON出力を強制
            "options": {
                "temperature": 0.1,   # 分析タスクは低温度で安定出力
            }
        }

        logger.debug(f"[Ollama] POST {self.chat_endpoint} | payload_size={len(user_content)}")
        response = requests.post(self.chat_endpoint, json=payload, timeout=self.timeout)
        response.raise_for_status()

        result = response.json()

        # /api/chat のレスポンス構造: {"message": {"role": "assistant", "content": "..."}}
        content_str = result.get("message", {}).get("content", "")
        if not content_str:
            raise ValueError(f"[Ollama] Empty content in /api/chat response: {result}")

        return self._parse_json_response(content_str)

    # ------------------------------------------------------------------
    # 内部実装: /api/generate エンドポイント (フォールバック)
    # ------------------------------------------------------------------
    def _call_generate_endpoint(self, system_prompt: str, user_content: str) -> List[Dict]:
        """
        Ollama /api/generate エンドポイントを呼び出す (フォールバック用)。
        """
        payload = {
            "model": self.model_name,
            "system": system_prompt,
            "prompt": user_content,
            "stream": False,
            "format": "json",
        }

        logger.debug(f"[Ollama] POST {self.generate_endpoint} (fallback)")
        response = requests.post(self.generate_endpoint, json=payload, timeout=self.timeout)
        response.raise_for_status()

        result = response.json()
        # /api/generate のレスポンス構造: {"response": "..."}
        content_str = result.get("response", "")
        if not content_str:
            raise ValueError(f"[Ollama] Empty content in /api/generate response: {result}")

        return self._parse_json_response(content_str)

    # ------------------------------------------------------------------
    # JSON パース共通処理
    # ------------------------------------------------------------------
    def _parse_json_response(self, content_str: str) -> List[Dict]:
        """
        LLMの応答文字列をJSONとしてパースし、list[dict] 形式に正規化する。
        """
        try:
            parsed = json.loads(content_str)
        except json.JSONDecodeError:
            # コードブロック(```json ... ```)に囲まれている場合を考慮して再試行
            cleaned = content_str.strip()
            if cleaned.startswith("```"):
                lines = cleaned.split("\n")
                # 最初の行 (```json) と最後の行 (```) を除去
                inner_lines = lines[1:] if lines[-1].strip() == "```" else lines[1:]
                if inner_lines and inner_lines[-1].strip() == "```":
                    inner_lines = inner_lines[:-1]
                cleaned = "\n".join(inner_lines)
            try:
                parsed = json.loads(cleaned)
            except json.JSONDecodeError as e:
                logger.error(f"[Ollama] JSON parse failed. Raw content: {content_str[:500]}")
                raise

        if isinstance(parsed, dict):
            return [parsed]
        elif isinstance(parsed, list):
            return parsed
        else:
            logger.error(f"[Ollama] Unexpected JSON type: {type(parsed)}")
            return []

    # ------------------------------------------------------------------
    # ユーティリティ: Ollamaサーバー上の利用可能モデル一覧を取得
    # ------------------------------------------------------------------
    @staticmethod
    def list_available_models(api_url: str) -> List[str]:
        """
        OllamaサーバーのGET /api/tags からモデル名一覧を取得する。
        接続確認・デバッグ用。
        """
        url = api_url.rstrip("/") + "/api/tags"
        try:
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            models = response.json().get("models", [])
            return [m["name"] for m in models]
        except Exception as e:
            logger.error(f"[Ollama] Failed to list models from {url}: {e}")
            return []
