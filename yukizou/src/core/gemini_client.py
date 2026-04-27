import logging
from typing import List, Dict

from src.core.base_ai_client import BaseAIClient

logger = logging.getLogger(__name__)

class GeminiClient(BaseAIClient):
    """
    Google Gemini API との連携を担当するクライアント（サブとして用意）。
    """
    def __init__(self, api_key: str):
        super().__init__(api_key)
        # TODO: Initialize Gemini client here

    async def get_analysis_async(self, system_prompt: str, user_content: str) -> List[Dict]:
        """
        Gemini APIへの非同期リクエストの実装予定地。
        """
        raise NotImplementedError("Gemini Async Client not implemented yet.")

    def get_analysis_sync(self, system_prompt: str, user_content: str) -> List[Dict]:
        """
        Gemini APIへの同期リクエストの実装予定地。
        """
        raise NotImplementedError("Gemini Sync Client not implemented yet.")
