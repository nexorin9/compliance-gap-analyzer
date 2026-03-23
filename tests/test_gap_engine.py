"""GapEngine 单元测试"""
import pytest
from pathlib import Path
import sys

# 添加 src 目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from src.analyzer.gap_engine import (
    GapEngine, GapResult, Severity,
    _calculate_level_gap, _determine_severity
)
from src.analyzer.clause_parser import Clause
from src.analyzer.data_connector import DepartmentStatus


class TestCalculateLevelGap:
    """测试等级差距计算"""

    def test_same_level(self):
        assert _calculate_level_gap("A", "A") == 0
        assert _calculate_level_gap("B", "B") == 0
        assert _calculate_level_gap("C", "C") == 0

    def test_one_level_gap(self):
        # 当前B，要求A，差距1级
        assert _calculate_level_gap("B", "A") == 1
        # 当前C，要求B，差距1级
        assert _calculate_level_gap("C", "B") == 1

    def test_two_level_gap(self):
        # 当前C，要求A，差距2级
        assert _calculate_level_gap("C", "A") == 2

    def test_exceed_requirement(self):
        # 当前A，要求B，属于超额完成
        assert _calculate_level_gap("A", "B") == -1
        # 当前A，要求C，超额2级
        assert _calculate_level_gap("A", "C") == -2


class TestDetermineSeverity:
    """测试严重程度判断"""

    def test_no_gap(self):
        assert _determine_severity(0) == Severity.NONE
        assert _determine_severity(-1) == Severity.NONE
        assert _determine_severity(-2) == Severity.NONE

    def test_one_level_gap(self):
        assert _determine_severity(1) == Severity.MODERATE

    def test_two_level_gap(self):
        assert _determine_severity(2) == Severity.SEVERE
        assert _determine_severity(3) == Severity.SEVERE


class TestGapResult:
    """测试 GapResult 数据类"""

    def test_is_compliant(self):
        result = GapResult(
            clause_id="MQ-001",
            clause_name="测试条款",
            category="medical_quality",
            required_level="A",
            current_level="A",
            level_gap=0,
            severity=Severity.NONE,
            gap_description="已达标",
            self_assessment="",
            check_points=[],
            keywords=[],
        )
        assert result.is_compliant() is True
        assert result.is_severe() is False

    def test_severe_gap(self):
        result = GapResult(
            clause_id="MQ-001",
            clause_name="测试条款",
            category="medical_quality",
            required_level="A",
            current_level="C",
            level_gap=2,
            severity=Severity.SEVERE,
            gap_description="严重不足",
            self_assessment="",
            check_points=[],
            keywords=[],
        )
        assert result.is_compliant() is False
        assert result.is_severe() is True
        assert result.is_moderate() is False

    def test_to_dict(self):
        result = GapResult(
            clause_id="MQ-001",
            clause_name="测试条款",
            category="medical_quality",
            required_level="A",
            current_level="B",
            level_gap=1,
            severity=Severity.MODERATE,
            gap_description="中等差距",
            self_assessment="自评说明",
            check_points=["检查点1", "检查点2"],
            keywords=["关键词1"],
        )
        d = result.to_dict()
        assert d["clause_id"] == "MQ-001"
        assert d["severity"] == "中等"
        assert d["severity_code"] == "MODERATE"
        assert d["is_compliant"] is False


class TestGapEngine:
    """测试 GapEngine 引擎"""

    def setup_method(self):
        """每个测试方法前的setup"""
        self.engine = GapEngine()

        # 测试用条款
        self.clause = Clause(
            id="MQ-001",
            category="medical_quality",
            name="医疗质量管理体系建设",
            required_level="A",
            keywords=["质量管理", "委员会"],
            check_points=["建立委员会", "明确职责"],
        )

    def test_analyze_compliant(self):
        """测试达标情况分析"""
        status = DepartmentStatus(
            clause_id="MQ-001",
            current_level="A",
            self_assessment="已建立完善的质量管理体系",
            evidence_list=["文件1.pdf"],
        )
        result = self.engine.analyze(self.clause, status)

        assert result.clause_id == "MQ-001"
        assert result.level_gap == 0
        assert result.severity == Severity.NONE
        assert result.is_compliant() is True
        assert "已达标" in result.gap_description

    def test_analyze_moderate_gap(self):
        """测试中等差距分析"""
        status = DepartmentStatus(
            clause_id="MQ-001",
            current_level="B",
            self_assessment="委员会职责分工不够细化",
            evidence_list=[],
        )
        result = self.engine.analyze(self.clause, status)

        assert result.level_gap == 1
        assert result.severity == Severity.MODERATE
        assert result.is_compliant() is False
        assert "中等" in result.gap_description

    def test_analyze_severe_gap(self):
        """测试严重差距分析"""
        status = DepartmentStatus(
            clause_id="MQ-001",
            current_level="C",
            self_assessment="尚未建立质量委员会",
            evidence_list=[],
        )
        result = self.engine.analyze(self.clause, status)

        assert result.level_gap == 2
        assert result.severity == Severity.SEVERE
        assert result.is_severe() is True
        assert "严重" in result.gap_description

    def test_analyze_exceed_requirement(self):
        """测试超额完成情况"""
        clause_b_required = Clause(
            id="MQ-003",
            category="medical_quality",
            name="临床路径管理",
            required_level="B",
            keywords=["临床路径"],
            check_points=["制定方案"],
        )
        status = DepartmentStatus(
            clause_id="MQ-003",
            current_level="A",
            self_assessment="临床路径实施效果良好",
            evidence_list=[],
        )
        result = self.engine.analyze(clause_b_required, status)

        assert result.level_gap == -1  # A比B高，超额1级
        assert result.severity == Severity.NONE
        assert result.is_compliant() is True
        assert "超额" in result.gap_description

    def test_analyze_batch(self):
        """测试批量分析"""
        clauses = [
            Clause(
                id="MQ-001",
                category="medical_quality",
                name="条款1",
                required_level="A",
                keywords=[],
                check_points=[],
            ),
            Clause(
                id="MQ-002",
                category="medical_quality",
                name="条款2",
                required_level="B",
                keywords=[],
                check_points=[],
            ),
        ]
        statuses = [
            DepartmentStatus(
                clause_id="MQ-001",
                current_level="A",
                self_assessment="达标",
                evidence_list=[],
            ),
            DepartmentStatus(
                clause_id="MQ-002",
                current_level="C",
                self_assessment="差距较大",
                evidence_list=[],
            ),
        ]

        results = self.engine.analyze_batch(clauses, statuses)

        assert len(results) == 2
        assert results[0].is_compliant() is True
        assert results[1].is_moderate() is True  # B要求C=1级差距=中等

    def test_analyze_missing_assessment(self):
        """测试缺少自评数据的情况"""
        results = self.engine.analyze_batch([self.clause], [])

        assert len(results) == 1
        result = results[0]
        assert result.current_level == "未自评"
        assert result.severity == Severity.MODERATE
        assert "尚未进行自评" in result.gap_description

    def test_get_gap_summary(self):
        """测试差距汇总统计"""
        clauses = [
            Clause(id="MQ-001", category="mq", name="t1", required_level="A", keywords=[], check_points=[]),
            Clause(id="MQ-002", category="mq", name="t2", required_level="A", keywords=[], check_points=[]),
            Clause(id="MQ-003", category="mq", name="t3", required_level="A", keywords=[], check_points=[]),
        ]
        statuses = [
            DepartmentStatus(clause_id="MQ-001", current_level="A", self_assessment="", evidence_list=[]),
            DepartmentStatus(clause_id="MQ-002", current_level="B", self_assessment="", evidence_list=[]),
            DepartmentStatus(clause_id="MQ-003", current_level="C", self_assessment="", evidence_list=[]),
        ]

        self.engine.analyze_batch(clauses, statuses)
        summary = self.engine.get_gap_summary()

        assert summary["total"] == 3
        assert summary["compliant"] == 1
        assert summary["non_compliant"] == 2
        assert summary["severe"] == 1
        assert summary["moderate"] == 1
        assert summary["compliance_rate"] == "33%"

    def test_get_severe_gaps(self):
        """测试获取严重差距列表"""
        clauses = [
            Clause(id="MQ-001", category="mq", name="t1", required_level="A", keywords=[], check_points=[]),
            Clause(id="MQ-002", category="mq", name="t2", required_level="A", keywords=[], check_points=[]),
        ]
        statuses = [
            DepartmentStatus(clause_id="MQ-001", current_level="A", self_assessment="", evidence_list=[]),
            DepartmentStatus(clause_id="MQ-002", current_level="C", self_assessment="", evidence_list=[]),
        ]

        self.engine.analyze_batch(clauses, statuses)
        severe = self.engine.get_severe_gaps()

        assert len(severe) == 1
        assert severe[0].clause_id == "MQ-002"


class TestGapEngineEdgeCases:
    """差距引擎边缘情况测试"""

    def test_clause_with_empty_check_points_and_keywords(self):
        """测试没有check_points和keywords的条款"""
        engine = GapEngine()
        clause = Clause(
            id="TEST-001",
            category="medical_quality",
            name="测试条款",
            required_level="A",
            keywords=[],  # 空
            check_points=[],  # 空
        )
        status = DepartmentStatus(
            clause_id="TEST-001",
            current_level="C",
            self_assessment="无佐证",
            evidence_list=[],
        )
        result = engine.analyze(clause, status)

        assert result.level_gap == 2
        assert result.severity == Severity.SEVERE
        assert "严重" in result.gap_description

    def test_unknown_category(self):
        """测试未知类别"""
        engine = GapEngine()
        clause = Clause(
            id="TEST-001",
            category="未知类别",
            name="测试条款",
            required_level="A",
            keywords=[],
            check_points=[],
        )
        status = DepartmentStatus(
            clause_id="TEST-001",
            current_level="C",
            self_assessment="",
            evidence_list=[],
        )
        result = engine.analyze(clause, status)

        # 应该使用默认权重，不应崩溃
        assert result.category == "未知类别"
        assert result.level_gap == 2
        assert result.severity == Severity.SEVERE

    def test_empty_batch_results(self):
        """测试空批量分析结果"""
        engine = GapEngine()
        results = engine.analyze_batch([], [])

        assert len(results) == 0
        summary = engine.get_gap_summary()
        assert summary["total"] == 0
        assert summary["compliance_rate"] == "0%"

    def test_clause_requiring_c_level(self):
        """测试要求C级（最低等级）的条款"""
        engine = GapEngine()
        clause = Clause(
            id="TEST-001",
            category="medical_quality",
            name="测试条款",
            required_level="C",
            keywords=[],
            check_points=[],
        )
        # 当前C级 - 达标
        status = DepartmentStatus(
            clause_id="TEST-001",
            current_level="C",
            self_assessment="",
            evidence_list=[],
        )
        result = engine.analyze(clause, status)
        assert result.level_gap == 0
        assert result.severity == Severity.NONE
        assert result.is_compliant() is True

        # 当前B级 - 超额
        status_b = DepartmentStatus(
            clause_id="TEST-001",
            current_level="B",
            self_assessment="",
            evidence_list=[],
        )
        result_b = engine.analyze(clause, status_b)
        assert result_b.level_gap == -1
        assert result_b.severity == Severity.NONE
        assert result_b.is_compliant() is True
        assert "超额" in result_b.gap_description

    def test_maximum_level_gap(self):
        """测试最大等级差距（从A到C，差距2级）"""
        engine = GapEngine()
        clause = Clause(
            id="TEST-001",
            category="medical_quality",
            name="测试条款",
            required_level="A",
            keywords=[],
            check_points=[],
        )
        status = DepartmentStatus(
            clause_id="TEST-001",
            current_level="C",
            self_assessment="完全不符合",
            evidence_list=[],
        )
        result = engine.analyze(clause, status)

        assert result.level_gap == 2
        assert result.severity == Severity.SEVERE
        assert result.is_severe() is True
        assert result.is_moderate() is False

    def test_multiple_clauses_only_one_non_compliant(self):
        """测试多条款只有一条不达标"""
        engine = GapEngine()
        clauses = [
            Clause(id="T1", category="mq", name="t1", required_level="A", keywords=[], check_points=[]),
            Clause(id="T2", category="mq", name="t2", required_level="A", keywords=[], check_points=[]),
            Clause(id="T3", category="mq", name="t3", required_level="A", keywords=[], check_points=[]),
        ]
        statuses = [
            DepartmentStatus(clause_id="T1", current_level="A", self_assessment="", evidence_list=[]),
            DepartmentStatus(clause_id="T2", current_level="A", self_assessment="", evidence_list=[]),
            DepartmentStatus(clause_id="T3", current_level="B", self_assessment="", evidence_list=[]),
        ]

        results = engine.analyze_batch(clauses, statuses)
        summary = engine.get_gap_summary()

        assert summary["total"] == 3
        assert summary["compliant"] == 2
        assert summary["non_compliant"] == 1
        # 2/3 = 66.67%，代码使用截断而非四舍五入
        assert summary["compliance_rate"] == "66%"

    def test_all_severe_gaps(self):
        """测试全部为严重差距"""
        engine = GapEngine()
        clauses = [
            Clause(id="T1", category="mq", name="t1", required_level="A", keywords=[], check_points=[]),
            Clause(id="T2", category="nursing", name="t2", required_level="A", keywords=[], check_points=[]),
        ]
        statuses = [
            DepartmentStatus(clause_id="T1", current_level="C", self_assessment="", evidence_list=[]),
            DepartmentStatus(clause_id="T2", current_level="C", self_assessment="", evidence_list=[]),
        ]

        engine.analyze_batch(clauses, statuses)
        summary = engine.get_gap_summary()

        assert summary["severe"] == 2
        assert summary["moderate"] == 0
        assert summary["compliant"] == 0

    def test_batch_with_missing_status(self):
        """测试批量分析时部分条款缺失状态"""
        engine = GapEngine()
        clauses = [
            Clause(id="T1", category="mq", name="t1", required_level="A", keywords=[], check_points=[]),
            Clause(id="T2", category="mq", name="t2", required_level="A", keywords=[], check_points=[]),
        ]
        # 只有T1的状态，T2缺失
        statuses = [
            DepartmentStatus(clause_id="T1", current_level="A", self_assessment="", evidence_list=[]),
        ]

        results = engine.analyze_batch(clauses, statuses)

        assert len(results) == 2
        # T1应该有结果
        r1 = results[0]
        assert r1.clause_id == "T1"
        assert r1.is_compliant() is True
        # T2应该使用默认值（未自评）
        r2 = results[1]
        assert r2.clause_id == "T2"
        assert r2.current_level == "未自评"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
