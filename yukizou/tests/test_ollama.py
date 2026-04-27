import sys
import os
import json
import asyncio

# プロジェクトルートをパスに追加
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.core.ollama_client import OllamaClient

async def test_connection():
    model_name = "qwen2.5:3b"
    client = OllamaClient(api_url="http://localhost:11434", model_name=model_name)
    
    system_prompt = "You are a helpful assistant. Always respond in JSON format."
    user_content = "Please provide a JSON object with a 'status' field set to 'ok' and a 'message' field saying 'Hello from Qwen'."
    
    print(f"Testing connection to Ollama with model: {model_name}...")
    try:
        results = await client.get_analysis_async(system_prompt, user_content)
        print("Response received successfully!")
        print(json.dumps(results, indent=2, ensure_ascii=False))
        
        if results and isinstance(results, list) and "status" in results[0]:
            print("\nVerification: SUCCESS")
        else:
            print("\nVerification: FAILED (Unexpected response format)")
            
    except Exception as e:
        print(f"\nVerification: FAILED with error: {e}")
        print("Make sure Ollama is running and the model is pulled (ollama pull qwen2.5:3b)")

if __name__ == "__main__":
    asyncio.run(test_connection())
