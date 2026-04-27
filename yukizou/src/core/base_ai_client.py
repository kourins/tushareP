from abc import ABC, abstractmethod
import logging

logger = logging.getLogger(__name__)

class BaseAIClient(ABC):
    """
    AIモデルとの通信を担う基底クラス。
    DeepSeek, Geminiなど、複数のLLMプロバイダーを同一のIFで扱うために利用。
    """
    def __init__(self, api_key: str):
        self.api_key = api_key

    @abstractmethod
    async def get_analysis_async(self, system_prompt: str, user_content: str) -> list[dict]:
        """
        非同期でAIモデルにリクエストを送信し、結果（JSON解析済み）をリスト形式で返す。
        
        Args:
            system_prompt (str): AIのロールや出力形式を指定するシステムプロンプト。
            user_content (str): 解析対象の入力データテキスト（各種パラメーターなど）。
            
        Returns:
            list[dict]: パースされたAIからの応答（JSON形式）のリスト。
        """
        pass

    @abstractmethod
    def get_analysis_sync(self, system_prompt: str, user_content: str) -> list[dict]:
        """
        同期処理でのAI推論（主にテストや個別検証用）。
        """
        pass
