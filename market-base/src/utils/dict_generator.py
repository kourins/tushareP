import json
import logging
import duckdb
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

_HERE = Path(__file__).resolve()
PROJECT_ROOT = _HERE.parent.parent.parent
TARGET_PATH = PROJECT_ROOT.parent / "shared_data" / "db_dictionary.json"
ANALYSIS_DB_PATH = PROJECT_ROOT.parent / "shared_data" / "analysis.duckdb"
RAW_DB_PATH = PROJECT_ROOT.parent / "shared_data" / "raw.duckdb"
METADATA_PATH = _HERE.parent / "tushare_metadata.json"

# Manual descriptions for calculated or specific fields that aren't directly from Tushare documentation
MANUAL_DESCRIPTIONS = {
    "stock": {
        "adj_open": {"ja": "復権始値", "en": "Adj Open", "remarks": "Forward adjusted"},
        "adj_high": {"ja": "復権高値", "en": "Adj High", "remarks": "Forward adjusted"},
        "adj_low": {"ja": "復権安値", "en": "Adj Low", "remarks": "Forward adjusted"},
        "adj_close": {"ja": "復権終値", "en": "Adj Close", "remarks": "Forward adjusted"},
        "ma5_close": {"ja": "5日移動平均", "en": "5D MA Close"},
        "ma20_close": {"ja": "20日移動平均", "en": "20D MA Close"},
        "ma200_close": {"ja": "200日移動平均", "en": "200D MA Close"},
        "ma5_vol": {"ja": "5日出来高移動平均", "en": "5D MA Volume"},
        "ma20_vol": {"ja": "20日出来高移動平均", "en": "20D MA Volume"},
        "ma200_vol": {"ja": "200日出来高移動平均", "en": "200D MA Volume"},
        "ma5_amount": {"ja": "5日売買代金移動平均", "en": "5D MA Amount"},
        "ma20_amount": {"ja": "20日売買代金移動平均", "en": "20D MA Amount"},
        "ma200_amount": {"ja": "200日売買代金移動平均", "en": "200D MA Amount"},
    },
    "canslim": {
        "eps_growth_3yr": {"ja": "過去3年EPS平均成長率", "en": "3yr EPS Growth"},
        "recent_eps_yoy_list": {"ja": "[AI用]直近EPS推移(JSON配列)", "en": "Recent EPS YOY List", "remarks": "JSON string array e.g. [-1,4,4,-20]"},
        "current_price": {"ja": "現在値", "en": "Current Price", "remarks": "Adjusted close used"},
        "high_52w": {"ja": "過去52週最高値", "en": "52-Week High", "remarks": "Adjusted price used"},
        "pct_from_high": {"ja": "最高値からの下落率", "en": "Pct from High"},
        "days_since_new_high": {"ja": "新高値からの経過日数", "en": "Days Since New High"},
        "vol_50d_avg": {"ja": "50日平均出来高", "en": "50-Day Avg Vol"},
        "vol_surge_ratio": {"ja": "出来高急増比率", "en": "Vol Surge Ratio", "remarks": "当日/50日均量"},
        "stock_1y_return": {"ja": "銘柄1年リターン", "en": "Stock 1Y Return"},
        "index_1y_return": {"ja": "指数1年リターン", "en": "Index 1Y Return", "remarks": "Vs 000001.SH"},
        "relative_return": {"ja": "相対リターン", "en": "Relative Return", "remarks": "stock - index return"},
        "market_trend": {"ja": "市場トレンド", "en": "Market Trend", "remarks": "Uptrend/Downtrend/Neutral"},
        "dist_days": {"ja": "売り抜け日", "en": "Distribution Days", "remarks": "Over last 25 days"},
        "is_follow_through_day": {"ja": "フォロースルーフラグ", "en": "Is Follow Through Day"},
    }
}

TABLE_META = {
    "stock_basic": {"ja": "上場銘柄マスタ", "en": "Listed Stock Master Data", "zh": "上市股票主数据"},
    "stock": {"ja": "株価・テクニカル指標 (日次)", "en": "Daily Stock Price and Technical Indicators", "zh": "每日股价与技术指标"},
    "canslim": {"ja": "CANSLIM評価用指標群", "en": "CANSLIM Assessment Indicators", "zh": "CANSLIM评估指标集"},
    "fina_indicator": {"ja": "財務指標", "en": "Financial Indicators", "zh": "财务指标"},
    "express": {"ja": "業績速報", "en": "Earnings Flash", "zh": "业绩快报"},
    "forecast": {"ja": "業績予想", "en": "Earnings Forecast", "zh": "业绩预告"},
    "fina_mainbz": {"ja": "主营業務構成", "en": "Main Business Composition", "zh": "主营业务构成"},
    "block_trade": {"ja": "大宗交易 (ブロックトレード)", "en": "Block Trade", "zh": "大宗交易"},
    "cyq_perf": {"ja": "筹码分布 (チップ分布)", "en": "Cost Distribution", "zh": "筹码分布"},
    "cyq_chips": {"ja": "筹码分布詳細 (チップ分布詳細)", "en": "Detailed Cost Distribution", "zh": "筹码分布详细"},
    "stk_ah_comparison": {"ja": "AH株比較", "en": "AH Shares Comparison", "zh": "AH股比价"},
    "moneyflow": {"ja": "個股資金流 (資金流入出)", "en": "Money Flow", "zh": "个股资金流"},
    "moneyflow_hsgt": {"ja": "沪深港通资金流向", "en": "HSGT Money Flow", "zh": "沪深港通资金流向"},
    "top_list": {"ja": "龍虎榜 (龍虎リスト)", "en": "Top List", "zh": "龙虎榜"},
    "top_inst": {"ja": "龍虎榜機構明細", "en": "Dragon Tiger Institution Detail", "zh": "龙虎榜机构明细"},
}

# Mapping common Chinese technical terms to Japanese
TRANS_MAP = {
    "代码": "コード",
    "日期": "日付",
    "每股": "1株当たり",
    "收益": "利益",
    "净利润": "純利益",
    "同比增长率": "前年同期比成長率",
    "利润": "利益",
    "营业": "営業",
    "收入": "収入",
    "资产": "資産",
    "负债": "負債",
    "现金流量": "キャッシュフロー",
    "总额": "総額",
    "比率": "比率",
}

def translate_zh_to_ja(zh_desc):
    if not zh_desc: return None
    ja_desc = zh_desc
    for zh, ja in TRANS_MAP.items():
        ja_desc = ja_desc.replace(zh, ja)
    return ja_desc

def run():
    logging.info("Starting automated DB Dictionary generation...")
    
    # 1. Load Scraped Metadata
    metadata = {}
    if METADATA_PATH.exists():
        with open(METADATA_PATH, "r", encoding="utf-8") as f:
            metadata = json.load(f)
        logging.info(f"Loaded Tushare metadata for {len(metadata)} APIs.")
    else:
        logging.warning(f"Metadata file not found at {METADATA_PATH}. Descriptions might be empty.")

    # Flatten metadata for easy lookup (column_name -> info)
    # We use a global map because some columns like 'ts_code' are shared
    field_descriptions = {}
    for api_name, fields in metadata.items():
        for field in fields:
            name = field["name"]
            if name not in field_descriptions or api_name == "fina_indicator":
                # Fina indicator is the most comprehensive, so it takes precedence
                field_descriptions[name] = field

    # 2. Inspect Database
    db_dict = {"tables": {}}
    
    # Check both Analysis and Raw DBs
    db_targets = [
        ("Analysis", ANALYSIS_DB_PATH),
        ("Raw", RAW_DB_PATH)
    ]
    
    for db_name, db_path in db_targets:
        if not db_path.exists():
            logging.warning(f"{db_name} DB not found at {db_path}. Skipping.")
            continue

        with duckdb.connect(str(db_path)) as con:
            tables = con.execute("SHOW TABLES").fetchall()
            
            for (table_name,) in tables:
                # Skip duplicated tables if already in dict (Analysis takes precedence)
                if table_name in db_dict["tables"]:
                    continue
                    
                logging.info(f"Processing table: {table_name} ({db_name})")
                
                # Get columns
                columns_info = con.execute(f"PRAGMA table_info({table_name})").fetchall()
                
                table_entry = {
                    "description": TABLE_META.get(table_name, {"ja": table_name, "en": table_name}),
                    "columns": {}
                }
                
                for cid, name, dtype, notnull, dflt_value, pk in columns_info:
                    # Check Manual First
                    manual = MANUAL_DESCRIPTIONS.get(table_name, {}).get(name)
                    
                    # Check Metadata Second
                    meta = field_descriptions.get(name)
                    
                    col_entry = {
                        "en": name.replace("_", " ").title(),
                        "ja": None,
                        "zh": None,
                        "type": dtype,
                        "unit": None,
                        "remarks": None
                    }
                    
                    if manual:
                        col_entry.update(manual)
                    elif meta:
                        zh_desc = meta.get("description_zh")
                        col_entry["zh"] = zh_desc
                        col_entry["ja"] = translate_zh_to_ja(zh_desc)
                        col_entry["remarks"] = "Auto-generated from Tushare"
                    
                    # Fallback to English if still None
                    if col_entry["ja"] is None:
                        col_entry["ja"] = col_entry["en"]
                    if col_entry["zh"] is None:
                        col_entry["zh"] = col_entry["en"]
                    
                    table_entry["columns"][name] = col_entry
                
                db_dict["tables"][table_name] = table_entry

    # 3. Save to JSON
    TARGET_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(TARGET_PATH, "w", encoding="utf-8") as f:
        json.dump(db_dict, f, indent=4, ensure_ascii=False)
        
    logging.info(f"Database Dictionary generated successfully with {len(db_dict['tables'])} tables.")

if __name__ == "__main__":
    run()
