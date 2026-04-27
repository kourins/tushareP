"""
src/core/openclaw_client.py
============================
OpenClaw Gateway への HTTP API クライアント。
各コールは独立したリクエストとして送信する（セッション履歴を持たない）。
"""
import requests
import json
from typing import Optional

OPENCLAW_BASE_URL = "http://localhost:18789"


def call_openclaw(prompt: str, model: str = "deepseek/deepseek-chat", timeout: int = 120) -> str:
    """
    OpenClaw Gateway の /v1/chat/completions エンドポイントを呼び出す。

    Parameters:
        prompt  : ユーザーへのプロンプト文字列
        model   : 使用モデル（デフォルト: deepseek/deepseek-chat）
        timeout : タイムアウト秒数

    Returns:
        モデルの応答テキスト（str）

    Raises:
        RuntimeError: 接続エラーや非200レスポンスの場合
    """
    url = f"{OPENCLAW_BASE_URL}/v1/chat/completions"
    payload = {
        "model": model,
        "messages": [
            {"role": "user", "content": prompt}
        ]
    }

    try:
        resp = requests.post(url, json=payload, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"]
    except requests.exceptions.ConnectionError:
        raise RuntimeError(
            f"OpenClaw Gateway に接続できません ({OPENCLAW_BASE_URL})。"
            " `./openclaw-start.sh` でGatewayが起動しているか確認してください。"
        )
    except requests.exceptions.Timeout:
        raise RuntimeError(f"OpenClaw へのリクエストがタイムアウトしました（{timeout}秒）。")
    except requests.exceptions.HTTPError as e:
        raise RuntimeError(f"OpenClaw API エラー: {e.response.status_code} {e.response.text}")
    except (KeyError, json.JSONDecodeError) as e:
        raise RuntimeError(f"OpenClaw レスポンスのパースに失敗しました: {e}")
