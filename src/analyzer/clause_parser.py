"""条款解析器 - 加载和查询等级评审条款数据"""
import json
from dataclasses import dataclass
from typing import Optional


@dataclass
class Clause:
    """条款数据结构"""
    id: str
    category: str
    name: str
    required_level: str
    keywords: list[str]
    check_points: list[str]

    def matches_category(self, category: str) -> bool:
        return self.category == category

    def matches_keyword(self, keyword: str) -> bool:
        kw_lower = keyword.lower()
        return (
            kw_lower in self.name.lower()
            or any(kw_lower in k.lower() for k in self.keywords)
            or any(kw_lower in cp.lower() for cp in self.check_points)
        )


@dataclass
class Category:
    """条款类别"""
    id: str
    name: str
    description: str


@dataclass
class StandardsData:
    """评审标准完整数据"""
    version: str
    grade: str
    categories: list[Category]
    clauses: list[Clause]


class ClauseParser:
    """条款解析器 - 加载JSON条款数据，支持按类别/级别筛选，提供条款查询接口"""

    def __init__(self, json_path: Optional[str] = None):
        self._json_path = json_path
        self._data: Optional[StandardsData] = None

    def load_standards(self, json_path: Optional[str] = None) -> StandardsData:
        """加载等级评审条款JSON文件"""
        path = json_path or self._json_path
        if path is None:
            raise ValueError("json_path must be provided")

        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)

        categories = [
            Category(id=c["id"], name=c["name"], description=c.get("description", ""))
            for c in raw.get("categories", [])
        ]

        clauses = [
            Clause(
                id=cl["id"],
                category=cl["category"],
                name=cl["name"],
                required_level=cl["required_level"],
                keywords=cl.get("keywords", []),
                check_points=cl.get("check_points", []),
            )
            for cl in raw.get("clauses", [])
        ]

        self._data = StandardsData(
            version=raw.get("version", ""),
            grade=raw.get("grade", ""),
            categories=categories,
            clauses=clauses,
        )
        return self._data

    def get_data(self) -> Optional[StandardsData]:
        """获取已加载的数据，若未加载则尝试加载"""
        if self._data is None:
            if self._json_path:
                self.load_standards()
        return self._data

    def get_clauses_by_category(self, category_id: str) -> list[Clause]:
        """按类别ID获取所有条款"""
        data = self.get_data()
        if data is None:
            return []
        return [c for c in data.clauses if c.category == category_id]

    def get_clause_by_id(self, clause_id: str) -> Optional[Clause]:
        """按条款ID获取单个条款"""
        data = self.get_data()
        if data is None:
            return None
        for clause in data.clauses:
            if clause.id == clause_id:
                return clause
        return None

    def get_all_clauses(self) -> list[Clause]:
        """获取所有条款"""
        data = self.get_data()
        if data is None:
            return []
        return list(data.clauses)

    def get_categories(self) -> list[Category]:
        """获取所有类别"""
        data = self.get_data()
        if data is None:
            return []
        return list(data.categories)

    def search_clauses(self, keyword: str) -> list[Clause]:
        """按关键词搜索条款（搜索名称、关键词、检查要点）"""
        data = self.get_data()
        if data is None:
            return []
        kw_lower = keyword.lower()
        return [
            c for c in data.clauses
            if kw_lower in c.name.lower()
            or any(kw_lower in k.lower() for k in c.keywords)
            or any(kw_lower in cp.lower() for cp in c.check_points)
        ]

    def get_clauses_by_level(self, level: str) -> list[Clause]:
        """按要求等级获取条款（A/B/C）"""
        data = self.get_data()
        if data is None:
            return []
        return [c for c in data.clauses if c.required_level == level]
