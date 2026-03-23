"""报告生成器单元测试"""
import json
import csv
import io
import pytest
from pathlib import Path
from src.analyzer.report_generator import (
    ReportGenerator,
    GapReport,
    CategorizedGap,
    PriorityFixItem,
    ReportMetadata,
    _calculate_priority_score,
    _build_category_summary,
)
from src.analyzer.gap_engine import GapResult, Severity


@pytest.fixture
def sample_gaps():
    """创建示例差距数据"""
    return [
        GapResult(
            clause_id="MQA-001",
            clause_name="医疗质量管理制度",
            category="医疗质量",
            required_level="A",
            current_level="B",
            level_gap=1,
            severity=Severity.MODERATE,
            gap_description="医疗质量管理制度不完善",
            self_assessment="已有基本制度",
            check_points=["制度文本", "执行记录"],
            keywords=["质量", "管理", "制度"],
        ),
        GapResult(
            clause_id="MQA-002",
            clause_name="病历质量管理",
            category="医疗质量",
            required_level="A",
            current_level="C",
            level_gap=2,
            severity=Severity.SEVERE,
            gap_description="病历质量存在重大缺陷",
            self_assessment="病历书写不规范",
            check_points=["病历完整性", "书写规范性"],
            keywords=["病历", "质量"],
        ),
        GapResult(
            clause_id="NUR-001",
            clause_name="护理人员培训",
            category="护理管理",
            required_level="B",
            current_level="B",
            level_gap=0,
            severity=Severity.NONE,
            gap_description="已达标",
            self_assessment="培训记录完整",
            check_points=["培训计划", "培训记录"],
            keywords=["护理", "培训"],
        ),
        GapResult(
            clause_id="INF-001",
            clause_name="院感监测报告",
            category="院感控制",
            required_level="A",
            current_level="C",
            level_gap=2,
            severity=Severity.SEVERE,
            gap_description="院感监测体系不健全",
            self_assessment="监测数据不完整",
            check_points=["监测指标", "报告制度"],
            keywords=["院感", "监测"],
        ),
    ]


class TestCalculatePriorityScore:
    """测试优先级评分计算"""

    def test_severe_medical_quality_high_priority(self):
        """严重医疗质量条款应该有高优先级"""
        gap = GapResult(
            clause_id="TEST-001",
            clause_name="测试条款",
            category="医疗质量",
            required_level="A",
            current_level="C",
            level_gap=2,
            severity=Severity.SEVERE,
            gap_description="测试",
            self_assessment="",
            check_points=[],
            keywords=[],
        )
        score = _calculate_priority_score(gap)
        # 严重程度权重5.0 × 医疗质量权重1.2 = 6.0
        assert score == pytest.approx(6.0, rel=0.01)

    def test_moderate_infection_control_high_priority(self):
        """中等院感控制条款应该有较高优先级（院感权重1.3）"""
        gap = GapResult(
            clause_id="TEST-002",
            clause_name="测试条款",
            category="院感控制",
            required_level="A",
            current_level="B",
            level_gap=1,
            severity=Severity.MODERATE,
            gap_description="测试",
            self_assessment="",
            check_points=[],
            keywords=[],
        )
        score = _calculate_priority_score(gap)
        # 中等程度权重3.0 × 院感权重1.3 = 3.9
        assert score == pytest.approx(3.9, rel=0.01)

    def test_no_gap_zero_priority(self):
        """已达标条款优先级为0"""
        gap = GapResult(
            clause_id="TEST-003",
            clause_name="测试条款",
            category="医疗质量",
            required_level="A",
            current_level="A",
            level_gap=0,
            severity=Severity.NONE,
            gap_description="已达标",
            self_assessment="",
            check_points=[],
            keywords=[],
        )
        score = _calculate_priority_score(gap)
        assert score == 0.0


class TestBuildCategorySummary:
    """测试分类汇总构建"""

    def test_single_category_summary(self, sample_gaps):
        """测试单类别汇总"""
        medical_gaps = [g for g in sample_gaps if g.category == "医疗质量"]
        summary = _build_category_summary(medical_gaps)

        assert "医疗质量" in summary
        assert summary["医疗质量"]["total"] == 2
        assert summary["医疗质量"]["compliant"] == 0
        assert summary["医疗质量"]["non_compliant"] == 2
        assert summary["医疗质量"]["severe"] == 1
        assert summary["医疗质量"]["moderate"] == 1

    def test_mixed_categories_summary(self, sample_gaps):
        """测试多类别汇总"""
        summary = _build_category_summary(sample_gaps)

        assert "医疗质量" in summary
        assert "护理管理" in summary
        assert "院感控制" in summary
        assert summary["护理管理"]["compliant"] == 1
        assert summary["院感控制"]["severe"] == 1


class TestReportGeneratorJSON:
    """测试JSON报告生成"""

    def test_generate_json_string(self, sample_gaps):
        """测试生成JSON字符串"""
        generator = ReportGenerator(department="测试科室")
        generator.add_gap_results(sample_gaps)

        json_str = generator.generate_json()

        assert json_str
        data = json.loads(json_str)
        assert data["metadata"]["department"] == "测试科室"
        assert data["metadata"]["total_clauses"] == 4
        assert data["metadata"]["compliant_count"] == 1
        assert data["metadata"]["non_compliant_count"] == 3
        assert len(data["categorized_gaps"]) == 3  # 只有未达标的

    def test_generate_json_file(self, sample_gaps, tmp_path):
        """测试生成JSON文件"""
        generator = ReportGenerator(department="测试科室")
        generator.add_gap_results(sample_gaps)

        output_file = tmp_path / "report.json"
        result_path = generator.generate_json(str(output_file))

        assert Path(result_path).exists()
        with open(result_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        assert data["metadata"]["department"] == "测试科室"

    def test_json_categorized_gaps_sorted(self, sample_gaps):
        """测试分类差距列表是否按优先级排序"""
        generator = ReportGenerator()
        generator.add_gap_results(sample_gaps)

        json_str = generator.generate_json()
        data = json.loads(json_str)

        gaps = data["categorized_gaps"]
        # 严重程度高的应该在前面
        severities = [g["severity"] for g in gaps]
        assert "严重" in severities[0]  # 第一个应该是严重的

    def test_json_priority_fix_list_top10(self, sample_gaps):
        """测试优先修复列表只包含前10项"""
        generator = ReportGenerator()
        generator.add_gap_results(sample_gaps)

        json_str = generator.generate_json()
        data = json.loads(json_str)

        assert len(data["priority_fix_list"]) <= 10


class TestReportGeneratorCSV:
    """测试CSV报告生成"""

    def test_generate_csv_string(self, sample_gaps):
        """测试生成CSV字符串"""
        generator = ReportGenerator(department="测试科室")
        generator.add_gap_results(sample_gaps)

        csv_str = generator.generate_csv()

        assert csv_str
        reader = csv.DictReader(io.StringIO(csv_str))
        rows = list(reader)
        # 应该有3行数据（3个未达标项）+ 1行表头
        assert len(rows) == 3

    def test_generate_csv_file(self, sample_gaps, tmp_path):
        """测试生成CSV文件"""
        generator = ReportGenerator(department="测试科室")
        generator.add_gap_results(sample_gaps)

        output_file = tmp_path / "report.csv"
        result_path = generator.generate_csv(str(output_file))

        assert Path(result_path).exists()

    def test_csv_all_compliant(self):
        """测试全部达标时的CSV生成"""
        gaps = [
            GapResult(
                clause_id="TEST-001",
                clause_name="测试条款",
                category="医疗质量",
                required_level="A",
                current_level="A",
                level_gap=0,
                severity=Severity.NONE,
                gap_description="已达标",
                self_assessment="",
                check_points=[],
                keywords=[],
            )
        ]

        generator = ReportGenerator()
        generator.add_gap_results(gaps)

        csv_str = generator.generate_csv()
        reader = csv.DictReader(io.StringIO(csv_str))
        rows = list(reader)

        assert len(rows) == 1
        assert "无差距项" in rows[0]["条款名称"]


class TestReportGeneratorMarkdown:
    """测试Markdown报告生成"""

    def test_generate_markdown_string(self, sample_gaps):
        """测试生成Markdown字符串"""
        generator = ReportGenerator(department="测试科室")
        generator.add_gap_results(sample_gaps)

        md_str = generator.generate_markdown()

        assert "# 等级评审合规差距分析报告" in md_str
        assert "测试科室" in md_str
        assert "## 基本信息" in md_str
        assert "## 分类汇总" in md_str
        assert "## 优先修复清单" in md_str
        assert "## 完整差距列表" in md_str

    def test_generate_markdown_file(self, sample_gaps, tmp_path):
        """测试生成Markdown文件"""
        generator = ReportGenerator(department="测试科室")
        generator.add_gap_results(sample_gaps)

        output_file = tmp_path / "report.md"
        result_path = generator.generate_markdown(str(output_file))

        assert Path(result_path).exists()
        with open(result_path, "r", encoding="utf-8") as f:
            content = f.read()
        assert "测试科室" in content

    def test_markdown_priority_fix_ordered(self, sample_gaps):
        """测试优先修复清单是否按优先级排序"""
        generator = ReportGenerator()
        generator.add_gap_results(sample_gaps)

        md_str = generator.generate_markdown()

        # 院感控制（权重1.3）严重程度应该排在医疗质量（权重1.2）之前
        infection_idx = md_str.find("院感监测报告")
        medical_idx = md_str.find("病历质量管理")
        assert infection_idx < medical_idx  # 院感应该在病历之前（更优先）


class TestReportSummary:
    """测试报告摘要"""

    def test_get_report_summary(self, sample_gaps):
        """测试获取报告摘要"""
        generator = ReportGenerator(department="测试科室")
        generator.add_gap_results(sample_gaps)

        summary = generator.get_report_summary()

        assert summary["total"] == 4
        assert summary["compliant"] == 1
        assert summary["non_compliant"] == 3
        assert summary["severe"] == 2
        assert summary["moderate"] == 1
        assert summary["compliance_rate"] == "25%"
        assert "医疗质量" in summary["category_summary"]
        assert "护理管理" in summary["category_summary"]
        assert "院感控制" in summary["category_summary"]

    def test_empty_gaps_summary(self):
        """测试空差距列表的摘要"""
        generator = ReportGenerator()
        summary = generator.get_report_summary()

        assert summary["total"] == 0
        assert summary["compliance_rate"] == "0%"


class TestEdgeCases:
    """边缘情况测试"""

    def test_unknown_category_weight(self):
        """测试未知类别使用默认权重"""
        gap = GapResult(
            clause_id="TEST-001",
            clause_name="测试条款",
            category="未知类别",
            required_level="A",
            current_level="C",
            level_gap=2,
            severity=Severity.SEVERE,
            gap_description="测试",
            self_assessment="",
            check_points=[],
            keywords=[],
        )
        score = _calculate_priority_score(gap)
        # 严重程度权重5.0 × 默认权重1.0 = 5.0
        assert score == pytest.approx(5.0, rel=0.01)

    def test_no_gaps_at_all(self):
        """测试完全没有差距的情况"""
        gaps = [
            GapResult(
                clause_id="TEST-001",
                clause_name="测试条款1",
                category="医疗质量",
                required_level="A",
                current_level="A",
                level_gap=0,
                severity=Severity.NONE,
                gap_description="已达标",
                self_assessment="",
                check_points=[],
                keywords=[],
            ),
            GapResult(
                clause_id="TEST-002",
                clause_name="测试条款2",
                category="护理管理",
                required_level="B",
                current_level="A",
                level_gap=-1,
                severity=Severity.NONE,
                gap_description="超额完成",
                self_assessment="",
                check_points=[],
                keywords=[],
            ),
        ]

        generator = ReportGenerator()
        generator.add_gap_results(gaps)

        summary = generator.get_report_summary()
        assert summary["non_compliant"] == 0
        assert summary["severe"] == 0
        assert summary["moderate"] == 0
        assert summary["compliance_rate"] == "100%"

    def test_multiple_categories_same_severity(self):
        """测试同一严重程度多类别的情况"""
        gaps = [
            GapResult(
                clause_id="MQA-001",
                clause_name="医疗质量条款",
                category="医疗质量",
                required_level="A",
                current_level="C",
                level_gap=2,
                severity=Severity.SEVERE,
                gap_description="严重差距",
                self_assessment="",
                check_points=[],
                keywords=[],
            ),
            GapResult(
                clause_id="INF-001",
                clause_name="院感控制条款",
                category="院感控制",
                required_level="A",
                current_level="C",
                level_gap=2,
                severity=Severity.SEVERE,
                gap_description="严重差距",
                self_assessment="",
                check_points=[],
                keywords=[],
            ),
        ]

        generator = ReportGenerator()
        generator.add_gap_results(gaps)

        json_str = generator.generate_json()
        data = json.loads(json_str)

        # 院感权重更高，应该排在前面
        assert data["priority_fix_list"][0]["category"] == "院感控制"
        assert data["priority_fix_list"][1]["category"] == "医疗质量"


class TestReportGeneratorEdgeCases:
    """报告生成器边缘情况测试"""

    def test_empty_report_no_gaps_added(self):
        """测试未添加任何差距的空报告"""
        generator = ReportGenerator(department="空报告科室")
        summary = generator.get_report_summary()

        assert summary["total"] == 0
        assert summary["compliance_rate"] == "0%"
        assert summary["non_compliant"] == 0

        # 生成JSON应该不崩溃
        json_str = generator.generate_json()
        data = json.loads(json_str)
        assert data["metadata"]["total_clauses"] == 0

    def test_single_clause_report(self):
        """测试单条款报告"""
        gaps = [
            GapResult(
                clause_id="TEST-001",
                clause_name="唯一条款",
                category="医疗质量",
                required_level="A",
                current_level="B",
                level_gap=1,
                severity=Severity.MODERATE,
                gap_description="中等差距",
                self_assessment="",
                check_points=[],
                keywords=[],
            )
        ]

        generator = ReportGenerator(department="单条款科室")
        generator.add_gap_results(gaps)

        summary = generator.get_report_summary()
        assert summary["total"] == 1
        assert summary["non_compliant"] == 1

        json_str = generator.generate_json()
        data = json.loads(json_str)
        assert len(data["categorized_gaps"]) == 1
        assert len(data["priority_fix_list"]) == 1

    def test_many_clauses_priority_top_10(self):
        """测试大量条款时优先修复清单限制为前10项"""
        gaps = []
        categories = ["医疗质量", "护理管理", "院感控制", "医政管理"]
        for i in range(20):
            gaps.append(
                GapResult(
                    clause_id=f"TEST-{i:03d}",
                    clause_name=f"条款{i}",
                    category=categories[i % len(categories)],
                    required_level="A",
                    current_level="C",
                    level_gap=2,
                    severity=Severity.SEVERE,
                    gap_description=f"严重差距{i}",
                    self_assessment="",
                    check_points=[],
                    keywords=[],
                )
            )

        generator = ReportGenerator()
        generator.add_gap_results(gaps)

        json_str = generator.generate_json()
        data = json.loads(json_str)

        # 优先修复清单应该只有10项
        assert len(data["priority_fix_list"]) == 10
        # 但完整差距列表应该有全部20项
        assert len(data["categorized_gaps"]) == 20

    def test_mixed_severity_all_levels(self):
        """测试混合严重程度的报告"""
        gaps = [
            GapResult(
                clause_id="T1", clause_name="t1", category="医疗质量",
                required_level="A", current_level="A", level_gap=0,
                severity=Severity.NONE, gap_description="已达标",
                self_assessment="", check_points=[], keywords=[],
            ),
            GapResult(
                clause_id="T2", clause_name="t2", category="医疗质量",
                required_level="A", current_level="B", level_gap=1,
                severity=Severity.MODERATE, gap_description="中等差距",
                self_assessment="", check_points=[], keywords=[],
            ),
            GapResult(
                clause_id="T3", clause_name="t3", category="医疗质量",
                required_level="A", current_level="C", level_gap=2,
                severity=Severity.SEVERE, gap_description="严重差距",
                self_assessment="", check_points=[], keywords=[],
            ),
        ]

        generator = ReportGenerator()
        generator.add_gap_results(gaps)

        summary = generator.get_report_summary()
        assert summary["total"] == 3
        assert summary["compliant"] == 1
        assert summary["moderate"] == 1
        assert summary["severe"] == 1
        assert summary["compliance_rate"] == "33%"

    def test_report_with_special_characters_in_name(self):
        """测试条款名称包含特殊字符"""
        gaps = [
            GapResult(
                clause_id="TEST-001",
                clause_name="条款（含特殊<>\"'字符）",
                category="医疗质量",
                required_level="A",
                current_level="C",
                level_gap=2,
                severity=Severity.SEVERE,
                gap_description="严重差距",
                self_assessment="自评<说明>\"引用\"",
                check_points=["检查点1", "检查点2"],
                keywords=["关键词"],
            )
        ]

        generator = ReportGenerator()
        generator.add_gap_results(gaps)

        json_str = generator.generate_json()
        data = json.loads(json_str)

        # 应该能正确处理特殊字符
        assert "特殊" in data["categorized_gaps"][0]["clause_name"]
        assert "<" not in data["metadata"]["department"]

    def test_category_with_no_gaps(self):
        """测试某类别全部达标"""
        gaps = [
            GapResult(
                clause_id="T1", clause_name="t1", category="医疗质量",
                required_level="A", current_level="A", level_gap=0,
                severity=Severity.NONE, gap_description="已达标",
                self_assessment="", check_points=[], keywords=[],
            ),
            GapResult(
                clause_id="T2", clause_name="t2", category="护理管理",
                required_level="A", current_level="C", level_gap=2,
                severity=Severity.SEVERE, gap_description="严重",
                self_assessment="", check_points=[], keywords=[],
            ),
        ]

        generator = ReportGenerator()
        generator.add_gap_results(gaps)

        summary = generator.get_report_summary()
        # 护理管理有差距，医疗质量已达标
        assert "医疗质量" in summary["category_summary"]
        assert summary["category_summary"]["医疗质量"]["non_compliant"] == 0
        assert summary["category_summary"]["护理管理"]["non_compliant"] == 1

    def test_empty_department_name(self):
        """测试空科室名称"""
        gaps = [
            GapResult(
                clause_id="T1", clause_name="t1", category="医疗质量",
                required_level="A", current_level="B", level_gap=1,
                severity=Severity.MODERATE, gap_description="中等",
                self_assessment="", check_points=[], keywords=[],
            )
        ]

        generator = ReportGenerator(department="")
        generator.add_gap_results(gaps)

        json_str = generator.generate_json()
        data = json.loads(json_str)
        assert data["metadata"]["department"] == ""

    def test_priority_fix_list_sorted_by_score(self):
        """测试优先修复清单按评分排序"""
        gaps = [
            GapResult(
                clause_id="T1", clause_name="严重", category="医疗质量",
                required_level="A", current_level="C", level_gap=2,
                severity=Severity.SEVERE, gap_description="",
                self_assessment="", check_points=[], keywords=[],
            ),
            GapResult(
                clause_id="T2", clause_name="中等", category="院感控制",
                required_level="A", current_level="B", level_gap=1,
                severity=Severity.MODERATE, gap_description="",
                self_assessment="", check_points=[], keywords=[],
            ),
        ]

        generator = ReportGenerator()
        generator.add_gap_results(gaps)

        json_str = generator.generate_json()
        data = json.loads(json_str)

        priority_list = data["priority_fix_list"]
        # 严重（医疗质量权重1.2×5.0=6.0）应该排在中等（院感权重1.3×3.0=3.9）之前
        assert priority_list[0]["severity"] == "严重"
        assert priority_list[1]["severity"] == "中等"

    def test_csv_with_all_compliant(self):
        """测试全部达标时的CSV - 合并为一行提示"""
        gaps = [
            GapResult(
                clause_id="T1", clause_name="t1", category="医疗质量",
                required_level="A", current_level="A", level_gap=0,
                severity=Severity.NONE, gap_description="已达标",
                self_assessment="", check_points=[], keywords=[],
            ),
            GapResult(
                clause_id="T2", clause_name="t2", category="护理管理",
                required_level="B", current_level="A", level_gap=-1,
                severity=Severity.NONE, gap_description="超额完成",
                self_assessment="", check_points=[], keywords=[],
            ),
        ]

        generator = ReportGenerator()
        generator.add_gap_results(gaps)

        csv_str = generator.generate_csv()
        reader = csv.DictReader(io.StringIO(csv_str))
        rows = list(reader)

        # 全部达标时，CSV只显示一行汇总信息
        assert len(rows) == 1
        assert "无差距项" in rows[0]["条款名称"]
