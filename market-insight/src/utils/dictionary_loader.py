import json
import logging
from pathlib import Path

_HERE = Path(__file__).resolve()
_PROJECT_ROOT = _HERE.parent.parent.parent.parent
_DATA_DIR = _PROJECT_ROOT / "shared_data"
_DICT_PATH = _DATA_DIR / "db_dictionary.json"

_DB_DICT = {}

def _load_dict():
    global _DB_DICT
    if not _DB_DICT:
        if _DICT_PATH.exists():
            try:
                with open(_DICT_PATH, "r", encoding="utf-8") as f:
                    _DB_DICT = json.load(f)
            except Exception as e:
                logging.error(f"Failed to load db_dictionary.json: {e}")
        else:
            logging.warning(f"db_dictionary.json not found at {_DICT_PATH}")

def get_col_info(table_name: str, col_name: str) -> dict:
    _load_dict()
    tables = _DB_DICT.get("tables", {})
    table_info = tables.get(table_name, {})
    columns = table_info.get("columns", {})
    return columns.get(col_name, {})

def get_unit(table_name: str, col_name: str) -> str:
    """Returns the unit (e.g., '%', '元', '社', '倍') or an empty string if null."""
    info = get_col_info(table_name, col_name)
    unit = info.get("unit")
    return unit if unit else ""

def get_label(table_name: str, col_name: str, lang: str = "ja") -> str:
    """Returns the translated label or the column name if not found."""
    info = get_col_info(table_name, col_name)
    return info.get(lang, col_name)
