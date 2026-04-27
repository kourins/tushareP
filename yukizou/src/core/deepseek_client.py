import json
import logging
import asyncio
# import aiohttp  # 非同期リクエスト用
import requests
from typing import List, Dict

from src.core.base_ai_client import BaseAIClient

logger = logging.getLogger(__name__)

class DeepSeekClient(BaseAIClient):
    """
    DeepSeek API との連携を担当するクライアント。
    BaseAIClientを継承し、非同期および同期のメソッドを実装する。
    """
    def __init__(self, api_key: str):
        super().__init__(api_key)
        self.api_url = "https://api.deepseek.com/chat/completions"

    async def get_analysis_async(self, system_prompt: str, user_content: str) -> List[Dict]:
        """
        DeepSeek APIへの非同期リクエスト。
        aiohttp を用いて実装予定。
        """
        # TODO: asyncリクエストの実装（aiohttpやhttpxなどを利用）
        # モックとして現在は同期メソッドを呼ぶだけにしている（最終的には非同期HTTP通信に書き換える）
        return await asyncio.to_thread(self.get_analysis_sync, system_prompt, user_content)

    def get_analysis_sync(self, system_prompt: str, user_content: str) -> List[Dict]:
        """
        DeepSeek APIへの同期リクエスト。
        """
        if not self.api_key:
            raise ValueError("DeepSeek API Key is missing.")

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}"
        }

        payload = {
            "model": "deepseek-chat",
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content}
            ],
            "response_format": {"type": "json_object"}, 
            "stream": False
        }

        try:
            response = requests.post(self.api_url, headers=headers, json=payload, timeout=600)
            response.raise_for_status()
            
            result = response.json()
            content_str = result['choices'][0]['message']['content']
            
            parsed_json = json.loads(content_str)
            
            # APIがdictを返した場合はlistにラップして統一インターフェースとする
            if isinstance(parsed_json, dict):
                return [parsed_json]
            elif isinstance(parsed_json, list):
                return parsed_json
            else:
                logger.error(f"Unexpected JSON struct: {parsed_json}")
                return []
                
        except Exception as e:
            logger.error(f"DeepSeek API Request failed: {e}")
            raise
