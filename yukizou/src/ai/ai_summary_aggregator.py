import os
import json
import logging
from pathlib import Path
from collections import defaultdict

logger = logging.getLogger(__name__)

class AISummaryAggregator:
    """
    全銘柄の ai_{model_id}_*.json を探索してランキングや一覧用ファイル (summary_{model_id}.json) を生成する。
    モデルごとにスコアや要約を集計し、market-insight等での「AI高評価ランキング」表示等を高速化する。
    """
    def __init__(self):
        self.project_root = Path(__file__).resolve().parent.parent.parent
        self.data_dir = self.project_root.parent / "shared_data" / "analysis"
        self.output_dir = self.project_root.parent / "shared_data" / "summary"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # 評価カテゴリ（プロンプトに依存）
        self.categories = ["Profitability", "Efficiency", "Solvency", "Growth", "PerShare_CF", "Forecast"]

    def run(self):
        logger.info(">>> Starting AI Summary Aggregation <<<")
        if not self.data_dir.exists():
            logger.warning(f"Data directory not found: {self.data_dir}")
            return
            
        # model_id -> list of summaries
        summaries_by_model = defaultdict(list)
        
        for stock_dir in self.data_dir.iterdir():
            if not stock_dir.is_dir():
                continue
                
            ts_code = stock_dir.name
            for ai_file in stock_dir.glob("ai_*.json"):
                parts = ai_file.name.split("_")
                if len(parts) >= 3:
                    model_id = parts[1]
                else:
                    model_id = "unknown"
                    
                try:
                    with open(ai_file, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    
                    # 必要なサマリー情報だけを抽出（リストが膨大になるのを防ぐため最小限に）
                    summary_item = {
                        "ts_code": ts_code,
                        "name": data.get("name", ""),
                        "updated_date": data.get("updated_date", ""),
                        "analysis_summary": data.get("analysis_summary", ""),
                        "scores": {}
                    }
                    total_score = 0
                    
                    if "Score" in data and isinstance(data["Score"], list):
                        # 超軽量配列フォーマット: "Score": [8, 7, 9, 6, 8, 5]
                        scores_list = data["Score"]
                        for i, cat in enumerate(self.categories):
                            score = scores_list[i] if i < len(scores_list) else 0
                            if not isinstance(score, (int, float)):
                                score = 0
                            summary_item["scores"][cat] = score
                            total_score += score
                    else:
                        for cat in self.categories:
                            if cat in data:
                                val = data[cat]
                                # 旧フォーマット: {"score": 8, "comment": "..."}
                                if isinstance(val, dict):
                                    score = val.get("score", 0)
                                # 新フォーマット: 8 (直接スコア)
                                else:
                                    score = val
                                    
                                # null や非数値 (LLMが稀に返す) を 0 として扱う
                                if not isinstance(score, (int, float)):
                                    score = 0
                                summary_item["scores"][cat] = score
                                total_score += score
                            
                    summary_item["total_score"] = total_score
                    summaries_by_model[model_id].append(summary_item)
                except Exception as e:
                    logger.error(f"Failed to read {ai_file}: {e}")
                    
        # 各モデルのサマリーをファイルに保存
        for model_id, items in summaries_by_model.items():
            # 合計スコアで降順ソートしておく（ランキング用）
            items.sort(key=lambda x: x.get("total_score", 0), reverse=True)
            
            out_file = self.output_dir / f"summary_{model_id}.json"
            try:
                with open(out_file, 'w', encoding='utf-8') as f:
                    json.dump(items, f, ensure_ascii=False, indent=2)
                logger.info(f"Aggregated {len(items)} records for model: [{model_id}] -> {out_file.name}")
            except Exception as e:
                logger.error(f"Failed to write summary for {model_id}: {e}")
                
        logger.info(">>> AI Summary Aggregation Finished <<<")

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    aggregator = AISummaryAggregator()
    aggregator.run()
