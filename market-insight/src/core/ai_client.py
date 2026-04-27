import json
from pathlib import Path
import streamlit as st
import glob

# AIデータの保存先パスを解決 (shared_data/analysis)
YUKIZOU_DATA_DIR = Path(__file__).resolve().parent.parent.parent.parent / "shared_data" / "analysis"

@st.cache_data(ttl=600)
def get_ai_analysis_models(ts_code: str) -> list[str]:
    """
    指定銘柄について、AI分析済みのモデル名のリストを取得する。
    例: ['deepseek-chat', 'ollama-llama3']
    """
    stock_dir = YUKIZOU_DATA_DIR / ts_code
    if not stock_dir.exists():
        return []
    
    files = stock_dir.glob("ai_*_financial_analysis.json")
    models = []
    for f in files:
        name_parts = f.name.split('_')
        if len(name_parts) >= 3:
            # "ai_{model_id}_financial_analysis.json"
            model_id = name_parts[1]
            models.append(model_id)
            
    return sorted(models)

@st.cache_data(ttl=600)
def get_ai_analysis_data(ts_code: str, model_id: str) -> dict:
    """
    指定銘柄・指定モデルのAI分析結果JSONを読み込む。
    """
    file_path = YUKIZOU_DATA_DIR / ts_code / f"ai_{model_id}_financial_analysis.json"
    
    if not file_path.exists():
        return {}
        
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        st.error(f"Failed to load AI data for {ts_code} ({model_id}): {e}")
        return {}
