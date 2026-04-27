"""
src/core/screening_engine.py
==============================
汎用スクリーニングエンジン（market-baseより移植）

analysis.duckdb の canslim テーブルをデータソースとして使用します。
"""

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

import duckdb

_HERE = Path(__file__).resolve().parent
ANALYSIS_DB_PATH = _HERE.parent.parent.parent / "shared_data" / "analysis.duckdb"
PROFILES_PATH = _HERE / "screening_profiles.json"

logger = logging.getLogger(__name__)


class ScreeningEngine:
    """汎用スクリーニングエンジン（market-insight版）"""

    def __init__(self, db_path: Path = ANALYSIS_DB_PATH):
        self.db_path = db_path
        self.profiles = self._load_profiles()

    def _load_profiles(self) -> Dict[str, Any]:
        if not PROFILES_PATH.exists():
            logger.error(f"プロファイルファイルが見つかりません: {PROFILES_PATH}")
            return {}
        try:
            with open(PROFILES_PATH, "r", encoding="utf-8") as f:
                return json.load(f).get("profiles", {})
        except json.JSONDecodeError as e:
            logger.error(f"プロファイルJSONの解析エラー: {e}")
            return {}

    def _build_where_clause(self, filters: List[Dict[str, Any]]) -> str:
        conditions = []
        for f in filters:
            field = f.get("field")
            operator = f.get("operator")
            value = f.get("value")
            if not all([field, operator, value is not None]):
                continue
            if isinstance(value, str):
                if operator == "==":
                    conditions.append(f"{field} = '{value}'")
                elif operator == "!=":
                    conditions.append(f"{field} != '{value}'")
                elif operator == "like":
                    conditions.append(f"{field} LIKE '%{value}%'")
            else:
                conditions.append(f"{field} {operator} {value}")
        return " AND ".join(conditions) if conditions else ""

    def _build_order_by_clause(self, sort_rules: List[Dict[str, str]]) -> str:
        items = []
        for rule in sort_rules:
            field = rule.get("field")
            order = rule.get("order", "asc").upper()
            if field:
                items.append(f"{field} {order}")
        return "ORDER BY " + ", ".join(items) if items else ""

    def list_profiles(self) -> List[Dict[str, Any]]:
        """利用可能なプロファイル一覧を返す"""
        return [
            {
                "id": pid,
                "name": p.get("name", pid),
                "description": p.get("description", ""),
                "filter_count": len(p.get("filters", [])),
                "limit": p.get("limit", 100),
            }
            for pid, p in self.profiles.items()
        ]

    def run_screening(
        self,
        profile_id: str,
        trade_date: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """
        指定されたプロファイルでスクリーニングを実行。

        Args:
            profile_id : プロファイルID
            trade_date : 対象日（YYYYMMDD）。None の場合は最新日
            limit      : 件数制限。None の場合はプロファイル設定値を使用

        Returns:
            スクリーニング結果の辞書リスト
        """
        if profile_id not in self.profiles:
            raise ValueError(
                f"プロファイル '{profile_id}' が見つかりません。"
                f"利用可能: {list(self.profiles.keys())}"
            )

        profile = self.profiles[profile_id]
        filters = profile.get("filters", [])
        sort_rules = profile.get("sort", [])
        output_fields = profile.get("output_fields", [])
        effective_limit = limit if limit is not None else profile.get("limit", 100)

        select_clause = "SELECT " + ", ".join(output_fields) if output_fields else "SELECT *"
        where_clause = self._build_where_clause(filters)
        order_by_clause = self._build_order_by_clause(sort_rules)

        date_condition = (
            f"trade_date = '{trade_date}'"
            if trade_date
            else "trade_date = (SELECT MAX(trade_date) FROM canslim)"
        )
        full_where = (
            f"({date_condition}) AND ({where_clause})" if where_clause else date_condition
        )

        sql = f"""
        {select_clause}
        FROM canslim
        WHERE {full_where}
        {order_by_clause}
        LIMIT {effective_limit}
        """

        if not self.db_path.exists():
            raise FileNotFoundError(
                f"analysis.duckdb が見つかりません: {self.db_path}\n"
                "market-base で `python manage.py analysis sync` を実行してください。"
            )

        with duckdb.connect(str(self.db_path), read_only=True) as con:
            result = con.execute(sql).fetchall()
            columns = [desc[0] for desc in con.description] if con.description else []

        return [dict(zip(columns, row)) for row in result]
