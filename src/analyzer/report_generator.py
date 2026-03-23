"""报告生成器 - 将差距分析结果生成为结构化报告（JSON/CSV/Markdown格式）"""
import csv
import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional, Any

from .gap_engine import GapResult, Severity
from .gap_llm_analyzer import LLMGapAnalysis


# 条款类别权重（用于优先级计算）
CATEGORY_WEIGHTS = {
    "医疗质量": 1.2,
    "护理管理": 1.1,
    "院感控制": 1.3,
    "医政管理": 1.0,
}

# 严重程度权重（用于优先级计算）
SEVERITY_WEIGHTS = {
    Severity.NONE: 0.0,
    Severity.SLIGHT: 1.0,
    Severity.MODERATE: 3.0,
    Severity.SEVERE: 5.0,
}


@dataclass
class ReportMetadata:
    """报告元数据"""
    title: str = "等级评审合规差距分析报告"
    department: str = "未知科室"
    analysis_date: str = ""
    total_clauses: int = 0
    compliant_count: int = 0
    non_compliant_count: int = 0
    compliance_rate: str = "0%"
    generated_by: str = "compliance-gap-analyzer"
    version: str = "1.0.0"

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "department": self.department,
            "analysis_date": self.analysis_date,
            "total_clauses": self.total_clauses,
            "compliant_count": self.compliant_count,
            "non_compliant_count": self.non_compliant_count,
            "compliance_rate": self.compliance_rate,
            "generated_by": self.generated_by,
            "version": self.version,
        }


@dataclass
class CategorizedGap:
    """分类差距项"""
    clause_id: str
    clause_name: str
    category: str
    required_level: str
    current_level: str
    severity: str
    gap_description: str
    priority_score: float = 0.0
    repair_steps: list[str] = field(default_factory=list)
    estimated_hours: float = 0.0
    required_resources: list[str] = field(default_factory=list)
    detailed_description: str = ""

    def to_dict(self) -> dict:
        return {
            "clause_id": self.clause_id,
            "clause_name": self.clause_name,
            "category": self.category,
            "required_level": self.required_level,
            "current_level": self.current_level,
            "severity": self.severity,
            "gap_description": self.gap_description,
            "priority_score": self.priority_score,
            "repair_steps": self.repair_steps,
            "estimated_hours": self.estimated_hours,
            "required_resources": self.required_resources,
            "detailed_description": self.detailed_description,
        }


@dataclass
class PriorityFixItem:
    """优先修复项"""
    clause_id: str
    clause_name: str
    category: str
    severity: str
    priority_score: float
    estimated_hours: float
    required_resources: list[str]
    repair_steps: list[str]

    def to_dict(self) -> dict:
        return {
            "clause_id": self.clause_id,
            "clause_name": self.clause_name,
            "category": self.category,
            "severity": self.severity,
            "priority_score": self.priority_score,
            "estimated_hours": self.estimated_hours,
            "required_resources": self.required_resources,
            "repair_steps": self.repair_steps,
        }


@dataclass
class GapReport:
    """完整差距分析报告"""
    metadata: ReportMetadata
    categorized_gaps: list[CategorizedGap]
    priority_fix_list: list[PriorityFixItem]
    category_summary: dict[str, dict[str, int]]

    def to_dict(self) -> dict:
        return {
            "metadata": self.metadata.to_dict(),
            "categorized_gaps": [g.to_dict() for g in self.categorized_gaps],
            "priority_fix_list": [p.to_dict() for p in self.priority_fix_list],
            "category_summary": self.category_summary,
        }


def _calculate_priority_score(gap: GapResult, llm_analysis: Optional[LLMGapAnalysis] = None) -> float:
    """计算优先级评分（严重程度 × 类别权重）"""
    severity_weight = SEVERITY_WEIGHTS.get(gap.severity, 1.0)
    category_weight = CATEGORY_WEIGHTS.get(gap.category, 1.0)

    base_score = severity_weight * category_weight

    # 如果有LLM分析结果，使用LLM的优先级评分
    if llm_analysis and llm_analysis.priority_score > 0:
        # 混合计算：60% LLM评分 + 40% 基础评分
        return llm_analysis.priority_score * 0.6 + base_score * 0.4

    return base_score


def _build_categorized_gap(
    gap: GapResult,
    llm_analysis: Optional[LLMGapAnalysis] = None
) -> CategorizedGap:
    """构建分类差距项"""
    priority_score = _calculate_priority_score(gap, llm_analysis)

    repair_steps = []
    estimated_hours = 0.0
    required_resources = []
    detailed_description = ""

    if llm_analysis:
        repair_steps = llm_analysis.repair_steps
        estimated_hours = llm_analysis.estimated_hours
        required_resources = llm_analysis.required_resources
        detailed_description = llm_analysis.detailed_description

    return CategorizedGap(
        clause_id=gap.clause_id,
        clause_name=gap.clause_name,
        category=gap.category,
        required_level=gap.required_level,
        current_level=gap.current_level,
        severity=gap.severity.value,
        gap_description=gap.gap_description,
        priority_score=priority_score,
        repair_steps=repair_steps,
        estimated_hours=estimated_hours,
        required_resources=required_resources,
        detailed_description=detailed_description,
    )


def _build_category_summary(gaps: list[GapResult]) -> dict[str, dict[str, int]]:
    """构建分类汇总"""
    summary: dict[str, dict[str, int]] = {}

    for gap in gaps:
        if gap.category not in summary:
            summary[gap.category] = {
                "total": 0,
                "compliant": 0,
                "non_compliant": 0,
                "severe": 0,
                "moderate": 0,
            }

        cat = summary[gap.category]
        cat["total"] += 1
        if gap.is_compliant():
            cat["compliant"] += 1
        else:
            cat["non_compliant"] += 1
        if gap.is_severe():
            cat["severe"] += 1
        elif gap.is_moderate():
            cat["moderate"] += 1

    return summary


class ReportGenerator:
    """报告生成器 - 将差距分析结果生成为结构化报告"""

    def __init__(self, department: str = "未知科室"):
        """
        初始化报告生成器

        Args:
            department: 科室名称
        """
        self.department = department
        self._gaps: list[GapResult] = []
        self._llm_analyses: dict[str, LLMGapAnalysis] = {}

    def add_gap_results(self, gaps: list[GapResult]) -> None:
        """添加差距分析结果"""
        self._gaps = gaps

    def add_llm_analyses(self, analyses: list[LLMGapAnalysis]) -> None:
        """添加LLM分析结果"""
        self._llm_analyses = {a.original_gap.clause_id: a for a in analyses}

    def _build_report(self) -> GapReport:
        """构建完整报告"""
        # 生成时间
        now = datetime.now()
        analysis_date = now.strftime("%Y-%m-%d %H:%M:%S")

        # 计算汇总
        total = len(self._gaps)
        compliant = sum(1 for g in self._gaps if g.is_compliant())
        non_compliant = total - compliant
        compliance_rate = f"{compliant * 100 // total}%" if total > 0 else "0%"

        # 构建元数据
        metadata = ReportMetadata(
            title="等级评审合规差距分析报告",
            department=self.department,
            analysis_date=analysis_date,
            total_clauses=total,
            compliant_count=compliant,
            non_compliant_count=non_compliant,
            compliance_rate=compliance_rate,
        )

        # 构建分类差距列表（只包含未达标的）
        categorized_gaps = []
        for gap in self._gaps:
            if not gap.is_compliant():
                llm_analysis = self._llm_analyses.get(gap.clause_id)
                categorized_gaps.append(_build_categorized_gap(gap, llm_analysis))

        # 按严重程度和优先级排序
        categorized_gaps.sort(
            key=lambda x: (-x.priority_score, -len(x.repair_steps))
        )

        # 构建优先修复列表（只取前10项）
        priority_fix_list = [
            PriorityFixItem(
                clause_id=g.clause_id,
                clause_name=g.clause_name,
                category=g.category,
                severity=g.severity,
                priority_score=g.priority_score,
                estimated_hours=g.estimated_hours,
                required_resources=g.required_resources,
                repair_steps=g.repair_steps,
            )
            for g in categorized_gaps[:10]
        ]

        # 构建分类汇总
        category_summary = _build_category_summary(self._gaps)

        return GapReport(
            metadata=metadata,
            categorized_gaps=categorized_gaps,
            priority_fix_list=priority_fix_list,
            category_summary=category_summary,
        )

    def generate_json(self, output_path: Optional[str] = None) -> str:
        """
        生成JSON格式报告

        Args:
            output_path: 输出文件路径（可选，不提供则返回字符串）

        Returns:
            JSON字符串（如果指定output_path则写入文件并返回路径）
        """
        report = self._build_report()
        json_str = json.dumps(report.to_dict(), ensure_ascii=False, indent=2)

        if output_path:
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(json_str)
            return output_path

        return json_str

    def generate_csv(self, output_path: Optional[str] = None) -> str:
        """
        生成CSV格式报告（只包含差距列表）

        Args:
            output_path: 输出文件路径（可选，不提供则返回字符串）

        Returns:
            CSV字符串（如果指定output_path则写入文件并返回路径）
        """
        report = self._build_report()

        rows = []
        for gap in report.categorized_gaps:
            rows.append({
                "条款ID": gap.clause_id,
                "条款名称": gap.clause_name,
                "类别": gap.category,
                "要求等级": gap.required_level,
                "当前等级": gap.current_level,
                "严重程度": gap.severity,
                "差距描述": gap.gap_description,
                "优先级评分": f"{gap.priority_score:.2f}",
                "预估工时": gap.estimated_hours,
                "所需资源": "; ".join(gap.required_resources),
                "修复步骤": "; ".join(gap.repair_steps),
                "详细描述": gap.detailed_description,
            })

        if not rows:
            rows.append({
                "条款ID": "",
                "条款名称": "无差距项",
                "类别": "",
                "要求等级": "",
                "当前等级": "",
                "严重程度": "",
                "差距描述": "所有条款均已达标",
                "优先级评分": "",
                "预估工时": "",
                "所需资源": "",
                "修复步骤": "",
                "详细描述": "",
            })

        # 生成CSV
        import io
        output = io.StringIO()
        if rows:
            writer = csv.DictWriter(output, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
        csv_str = output.getvalue()

        if output_path:
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, "w", encoding="utf-8-sig", newline="") as f:
                f.write(csv_str)
            return output_path

        return csv_str

    def generate_markdown(self, output_path: Optional[str] = None) -> str:
        """
        生成Markdown格式报告

        Args:
            output_path: 输出文件路径（可选，不提供则返回字符串）

        Returns:
            Markdown字符串（如果指定output_path则写入文件并返回路径）
        """
        report = self._build_report()
        md_lines = []

        # 标题
        md_lines.append(f"# {report.metadata.title}")
        md_lines.append("")

        # 基本信息
        md_lines.append("## 基本信息")
        md_lines.append("")
        md_lines.append("| 项目 | 内容 |")
        md_lines.append("| --- | --- |")
        md_lines.append(f"| 科室 | {report.metadata.department} |")
        md_lines.append(f"| 分析时间 | {report.metadata.analysis_date} |")
        md_lines.append(f"| 总条款数 | {report.metadata.total_clauses} |")
        md_lines.append(f"| 达标数 | {report.metadata.compliant_count} |")
        md_lines.append(f"| 差距数 | {report.metadata.non_compliant_count} |")
        md_lines.append(f"| 达标率 | {report.metadata.compliance_rate} |")
        md_lines.append("")

        # 分类汇总
        md_lines.append("## 分类汇总")
        md_lines.append("")
        md_lines.append("| 类别 | 总数 | 达标 | 差距 | 严重 | 中等 |")
        md_lines.append("| --- | --- | --- | --- | --- | --- |")
        for category, stats in report.category_summary.items():
            md_lines.append(
                f"| {category} | {stats['total']} | {stats['compliant']} | "
                f"{stats['non_compliant']} | {stats['severe']} | {stats['moderate']} |"
            )
        md_lines.append("")

        # 优先修复列表
        if report.priority_fix_list:
            md_lines.append("## 优先修复清单（Top 10）")
            md_lines.append("")
            for i, item in enumerate(report.priority_fix_list, 1):
                md_lines.append(f"### {i}. {item.clause_name}")
                md_lines.append("")
                md_lines.append(f"- **条款ID**: {item.clause_id}")
                md_lines.append(f"- **类别**: {item.category}")
                md_lines.append(f"- **严重程度**: {item.severity}")
                md_lines.append(f"- **优先级评分**: {item.priority_score:.2f}")
                md_lines.append(f"- **预估工时**: {item.estimated_hours} 小时")
                if item.required_resources:
                    md_lines.append(f"- **所需资源**: {', '.join(item.required_resources)}")
                if item.repair_steps:
                    md_lines.append("")
                    md_lines.append("**修复步骤**:")
                    for step in item.repair_steps:
                        md_lines.append(f"  {step}")
                md_lines.append("")

        # 完整差距列表
        md_lines.append("## 完整差距列表")
        md_lines.append("")
        for gap in report.categorized_gaps:
            md_lines.append(f"### {gap.clause_name}")
            md_lines.append("")
            md_lines.append(f"- **条款ID**: {gap.clause_id}")
            md_lines.append(f"- **类别**: {gap.category}")
            md_lines.append(f"- **要求等级**: {gap.required_level}")
            md_lines.append(f"- **当前等级**: {gap.current_level}")
            md_lines.append(f"- **严重程度**: {gap.severity}")
            md_lines.append(f"- **差距描述**: {gap.gap_description}")
            md_lines.append(f"- **优先级评分**: {gap.priority_score:.2f}")
            if gap.estimated_hours > 0:
                md_lines.append(f"- **预估工时**: {gap.estimated_hours} 小时")
            if gap.required_resources:
                md_lines.append(f"- **所需资源**: {', '.join(gap.required_resources)}")
            if gap.detailed_description:
                md_lines.append("")
                md_lines.append(f"**详细分析**: {gap.detailed_description}")
            if gap.repair_steps:
                md_lines.append("")
                md_lines.append("**修复步骤**:")
                for step in gap.repair_steps:
                    md_lines.append(f"  {step}")
            md_lines.append("")

        md_str = "\n".join(md_lines)

        if output_path:
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(md_str)
            return output_path

        return md_str

    def get_report_summary(self) -> dict[str, Any]:
        """获取报告摘要（不生成完整报告）"""
        total = len(self._gaps)
        compliant = sum(1 for g in self._gaps if g.is_compliant())
        non_compliant = total - compliant
        severe = sum(1 for g in self._gaps if g.is_severe())
        moderate = sum(1 for g in self._gaps if g.is_moderate())

        return {
            "total": total,
            "compliant": compliant,
            "non_compliant": non_compliant,
            "severe": severe,
            "moderate": moderate,
            "compliance_rate": f"{compliant * 100 // total}%" if total > 0 else "0%",
            "category_summary": _build_category_summary(self._gaps),
        }
