"""条款解析器单元测试"""
import json
import tempfile
from pathlib import Path

import pytest

from src.analyzer.clause_parser import Clause, ClauseParser, Category


@pytest.fixture
def sample_standards_json():
    """创建临时标准JSON文件"""
    data = {
        "version": "2024",
        "grade": "三级医院评审标准",
        "categories": [
            {"id": "medical_quality", "name": "医疗质量", "description": "医疗质量管理与持续改进"},
            {"id": "nursing_management", "name": "护理管理", "description": "护理质量与安全管理"},
        ],
        "clauses": [
            {
                "id": "MQ-001",
                "category": "medical_quality",
                "name": "医疗质量管理体系建设",
                "required_level": "A",
                "keywords": ["质量管理体系", "组织架构", "职责分工"],
                "check_points": ["建立完善的医疗质量管理体系", "设置质量与安全管理委员会"],
            },
            {
                "id": "MQ-002",
                "category": "medical_quality",
                "name": "病历质量管理制度",
                "required_level": "B",
                "keywords": ["病历书写", "病历质量"],
                "check_points": ["建立健全病历质量管理制度", "实行病历书写规范化管理"],
            },
            {
                "id": "NM-001",
                "category": "nursing_management",
                "name": "护理组织管理体系",
                "required_level": "A",
                "keywords": ["护理管理", "组织架构"],
                "check_points": ["建立护理管理组织体系", "护理部独立设置"],
            },
        ],
    }
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".json", delete=False, encoding="utf-8"
    ) as f:
        json.dump(data, f, ensure_ascii=False)
        return Path(f.name)


class TestClause:
    def test_matches_category(self):
        clause = Clause(
            id="MQ-001",
            category="medical_quality",
            name="测试条款",
            required_level="A",
            keywords=["测试"],
            check_points=["测试点"],
        )
        assert clause.matches_category("medical_quality") is True
        assert clause.matches_category("nursing_management") is False

    def test_matches_keyword(self):
        clause = Clause(
            id="MQ-001",
            category="medical_quality",
            name="医疗质量管理体系",
            required_level="A",
            keywords=["质量管理", "体系"],
            check_points=["建立质量管理体系"],
        )
        assert clause.matches_keyword("质量") is True
        assert clause.matches_keyword("体系") is True
        assert clause.matches_keyword("护理") is False


class TestClauseParser:
    def test_load_standards(self, sample_standards_json):
        parser = ClauseParser(str(sample_standards_json))
        data = parser.load_standards()
        assert data.version == "2024"
        assert data.grade == "三级医院评审标准"
        assert len(data.categories) == 2
        assert len(data.clauses) == 3

    def test_load_standards_file_not_found(self):
        parser = ClauseParser("/nonexistent/path.json")
        with pytest.raises(FileNotFoundError):
            parser.load_standards()

    def test_get_clause_by_id(self, sample_standards_json):
        parser = ClauseParser(str(sample_standards_json))
        parser.load_standards()
        clause = parser.get_clause_by_id("MQ-001")
        assert clause is not None
        assert clause.name == "医疗质量管理体系建设"
        assert clause.required_level == "A"

    def test_get_clause_by_id_not_found(self, sample_standards_json):
        parser = ClauseParser(str(sample_standards_json))
        parser.load_standards()
        clause = parser.get_clause_by_id("INVALID-ID")
        assert clause is None

    def test_get_clauses_by_category(self, sample_standards_json):
        parser = ClauseParser(str(sample_standards_json))
        parser.load_standards()
        clauses = parser.get_clauses_by_category("medical_quality")
        assert len(clauses) == 2
        assert all(c.category == "medical_quality" for c in clauses)

    def test_get_clauses_by_category_empty(self, sample_standards_json):
        parser = ClauseParser(str(sample_standards_json))
        parser.load_standards()
        clauses = parser.get_clauses_by_category("nonexistent_category")
        assert len(clauses) == 0

    def test_get_all_clauses(self, sample_standards_json):
        parser = ClauseParser(str(sample_standards_json))
        parser.load_standards()
        clauses = parser.get_all_clauses()
        assert len(clauses) == 3

    def test_get_categories(self, sample_standards_json):
        parser = ClauseParser(str(sample_standards_json))
        parser.load_standards()
        categories = parser.get_categories()
        assert len(categories) == 2
        assert categories[0].id == "medical_quality"
        assert categories[0].name == "医疗质量"

    def test_search_clauses(self, sample_standards_json):
        parser = ClauseParser(str(sample_standards_json))
        parser.load_standards()
        results = parser.search_clauses("病历")
        assert len(results) == 1
        assert results[0].id == "MQ-002"

    def test_search_clauses_by_keyword(self, sample_standards_json):
        parser = ClauseParser(str(sample_standards_json))
        parser.load_standards()
        results = parser.search_clauses("质量")
        assert len(results) == 2  # MQ-001 and MQ-002 both have 质量

    def test_get_clauses_by_level(self, sample_standards_json):
        parser = ClauseParser(str(sample_standards_json))
        parser.load_standards()
        a_clauses = parser.get_clauses_by_level("A")
        assert len(a_clauses) == 2  # MQ-001, NM-001
        b_clauses = parser.get_clauses_by_level("B")
        assert len(b_clauses) == 1  # MQ-002

    def test_get_data_before_load(self):
        parser = ClauseParser()
        assert parser.get_data() is None

    def test_search_no_results(self, sample_standards_json):
        parser = ClauseParser(str(sample_standards_json))
        parser.load_standards()
        results = parser.search_clauses("不存在的关键词")
        assert len(results) == 0


class TestClauseParserEdgeCases:
    """条款解析器边缘情况测试"""

    def test_empty_clauses_list(self):
        """测试空条款列表"""
        data = {
            "version": "2024",
            "grade": "三级医院评审标准",
            "categories": [],
            "clauses": [],
        }
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump(data, f, ensure_ascii=False)
            path = Path(f.name)
        try:
            parser = ClauseParser(str(path))
            result = parser.load_standards()
            assert len(result.clauses) == 0
            assert len(result.categories) == 0
        finally:
            path.unlink()

    def test_missing_required_level_field(self):
        """测试缺失required_level字段 - 代码会抛出KeyError"""
        data = {
            "version": "2024",
            "grade": "测试",
            "categories": [],
            "clauses": [
                {
                    "id": "TEST-001",
                    "category": "test",
                    "name": "测试条款",
                    # missing required_level
                    "keywords": [],
                    "check_points": [],
                }
            ],
        }
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump(data, f, ensure_ascii=False)
            path = Path(f.name)
        try:
            parser = ClauseParser(str(path))
            with pytest.raises(KeyError):
                parser.load_standards()
        finally:
            path.unlink()

    def test_missing_name_field(self):
        """测试缺失name字段 - 代码会抛出KeyError"""
        data = {
            "version": "2024",
            "grade": "测试",
            "categories": [],
            "clauses": [
                {
                    "id": "TEST-001",
                    "category": "test",
                    # missing name
                    "required_level": "A",
                    "keywords": [],
                    "check_points": [],
                }
            ],
        }
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump(data, f, ensure_ascii=False)
            path = Path(f.name)
        try:
            parser = ClauseParser(str(path))
            with pytest.raises(KeyError):
                parser.load_standards()
        finally:
            path.unlink()

    def test_missing_category_field(self):
        """测试缺失category字段 - 代码会抛出KeyError"""
        data = {
            "version": "2024",
            "grade": "测试",
            "categories": [],
            "clauses": [
                {
                    "id": "TEST-001",
                    # missing category
                    "name": "测试条款",
                    "required_level": "A",
                    "keywords": [],
                    "check_points": [],
                }
            ],
        }
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump(data, f, ensure_ascii=False)
            path = Path(f.name)
        try:
            parser = ClauseParser(str(path))
            with pytest.raises(KeyError):
                parser.load_standards()
        finally:
            path.unlink()

    def test_malformed_json(self):
        """测试格式错误的JSON"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            f.write("{ invalid json content }")
            path = Path(f.name)
        try:
            parser = ClauseParser(str(path))
            with pytest.raises(json.JSONDecodeError):
                parser.load_standards()
        finally:
            path.unlink()

    def test_empty_keywords_and_check_points(self):
        """测试空的keywords和check_points"""
        data = {
            "version": "2024",
            "grade": "测试",
            "categories": [],
            "clauses": [
                {
                    "id": "TEST-001",
                    "category": "test",
                    "name": "测试条款",
                    "required_level": "A",
                    "keywords": [],
                    "check_points": [],
                }
            ],
        }
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump(data, f, ensure_ascii=False)
            path = Path(f.name)
        try:
            parser = ClauseParser(str(path))
            result = parser.load_standards()
            clause = result.clauses[0]
            assert clause.keywords == []
            assert clause.check_points == []
            # 搜索空关键词应该返回该条款（因为名称匹配）
            results = parser.search_clauses("测试")
            assert len(results) == 1
        finally:
            path.unlink()

    def test_missing_version_and_grade(self):
        """测试缺失version和grade字段"""
        data = {
            "categories": [],
            "clauses": [
                {
                    "id": "TEST-001",
                    "category": "test",
                    "name": "测试条款",
                    "required_level": "A",
                    "keywords": [],
                    "check_points": [],
                }
            ],
        }
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump(data, f, ensure_ascii=False)
            path = Path(f.name)
        try:
            parser = ClauseParser(str(path))
            result = parser.load_standards()
            assert result.version == ""
            assert result.grade == ""
        finally:
            path.unlink()

    def test_missing_categories_list(self):
        """测试缺失categories列表"""
        data = {
            "version": "2024",
            "grade": "测试",
            "clauses": [
                {
                    "id": "TEST-001",
                    "category": "test",
                    "name": "测试条款",
                    "required_level": "A",
                    "keywords": [],
                    "check_points": [],
                }
            ],
        }
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump(data, f, ensure_ascii=False)
            path = Path(f.name)
        try:
            parser = ClauseParser(str(path))
            result = parser.load_standards()
            assert result.categories == []
        finally:
            path.unlink()

    def test_clause_id_uniqueness(self):
        """测试条款ID是否唯一（允许重复ID存在）"""
        data = {
            "version": "2024",
            "grade": "测试",
            "categories": [],
            "clauses": [
                {
                    "id": "TEST-001",
                    "category": "test",
                    "name": "测试条款1",
                    "required_level": "A",
                    "keywords": [],
                    "check_points": [],
                },
                {
                    "id": "TEST-001",  # 重复ID
                    "category": "test",
                    "name": "测试条款2",
                    "required_level": "B",
                    "keywords": [],
                    "check_points": [],
                },
            ],
        }
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump(data, f, ensure_ascii=False)
            path = Path(f.name)
        try:
            parser = ClauseParser(str(path))
            result = parser.load_standards()
            # 两个条款都被加载
            assert len(result.clauses) == 2
            # 但get_clause_by_id只返回第一个
            clause = parser.get_clause_by_id("TEST-001")
            assert clause is not None
        finally:
            path.unlink()

    def test_search_case_insensitive(self):
        """测试搜索是否大小写不敏感"""
        data = {
            "version": "2024",
            "grade": "测试",
            "categories": [],
            "clauses": [
                {
                    "id": "TEST-001",
                    "category": "test",
                    "name": "Medical Quality Management",
                    "required_level": "A",
                    "keywords": ["Quality", "Management"],
                    "check_points": [],
                },
            ],
        }
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump(data, f, ensure_ascii=False)
            path = Path(f.name)
        try:
            parser = ClauseParser(str(path))
            parser.load_standards()
            # 大写搜索
            results = parser.search_clauses("QUALITY")
            assert len(results) == 1
            # 小写搜索
            results = parser.search_clauses("quality")
            assert len(results) == 1
            # 混合大小写搜索
            results = parser.search_clauses("QuAlItY")
            assert len(results) == 1
        finally:
            path.unlink()
