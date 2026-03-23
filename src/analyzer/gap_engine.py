"""差距比对引擎 - 将科室现状与条款要求比对，判断差距并计算严重程度"""
from dataclasses import dataclass
from enum import Enum

from .clause_parser import Clause
from .data_connector import DepartmentStatus


class Severity(Enum):
    """严重程度枚举"""
    NONE = "无差距"      # 完全达标
    SLIGHT = "轻微"     # 略微不足但可接受
    MODERATE = "中等"   # 差距明显需要改进
    SEVERE = "严重"     # 重大差距必须优先处理


# 等级优先级（A最高，C最低）
LEVEL_PRIORITY = {"A": 3, "B": 2, "C": 1}


def _calculate_level_gap(current: str, required: str) -> int:
    """计算等级差距（当前等级与要求等级的差距）

    Args:
        current: 当前等级（A/B/C）
        required: 要求等级（A/B/C）

    Returns:
        差距级别数，正数表示落后，0表示达标，负数表示超前
    """
    current_val = LEVEL_PRIORITY.get(current, 0)
    required_val = LEVEL_PRIORITY.get(required, 0)
    return required_val - current_val


def _determine_severity(level_gap: int) -> Severity:
    """根据等级差距确定严重程度

    Args:
        level_gap: 等级差距（required - current）

    Returns:
        严重程度枚举
    """
    if level_gap <= 0:
        return Severity.NONE
    elif level_gap == 1:
        return Severity.MODERATE
    else:  # >= 2
        return Severity.SEVERE


@dataclass
class GapResult:
    """差距分析结果数据结构"""
    clause_id: str
    clause_name: str
    category: str
    required_level: str
    current_level: str
    level_gap: int
    severity: Severity
    gap_description: str
    self_assessment: str
    check_points: list[str]
    keywords: list[str]

    def is_compliant(self) -> bool:
        """判断是否达标（无差距或已达标）"""
        return self.level_gap <= 0

    def is_severe(self) -> bool:
        """判断是否严重（需优先处理）"""
        return self.severity == Severity.SEVERE

    def is_moderate(self) -> bool:
        """判断是否中等差距"""
        return self.severity == Severity.MODERATE

    def to_dict(self) -> dict:
        """转换为字典格式"""
        return {
            "clause_id": self.clause_id,
            "clause_name": self.clause_name,
            "category": self.category,
            "required_level": self.required_level,
            "current_level": self.current_level,
            "level_gap": self.level_gap,
            "severity": self.severity.value,
            "severity_code": self.severity.name,
            "gap_description": self.gap_description,
            "self_assessment": self.self_assessment,
            "check_points": self.check_points,
            "keywords": self.keywords,
            "is_compliant": self.is_compliant(),
        }


class GapEngine:
    """差距比对引擎 - 核心比对逻辑，将科室现状与条款要求比对，判断差距并计算严重程度"""

    def __init__(self):
        self._results: list[GapResult] = []

    def analyze(self, clause: Clause, department_status: DepartmentStatus) -> GapResult:
        """
        分析单个条款的差距

        Args:
            clause: 评审条款对象
            department_status: 科室现状数据

        Returns:
            GapResult 差距分析结果
        """
        current = department_status.current_level
        required = clause.required_level

        # 计算等级差距
        level_gap = _calculate_level_gap(current, required)

        # 确定严重程度
        severity = _determine_severity(level_gap)

        # 生成差距描述
        gap_description = self._generate_gap_description(
            clause, department_status, level_gap, severity
        )

        return GapResult(
            clause_id=clause.id,
            clause_name=clause.name,
            category=clause.category,
            required_level=required,
            current_level=current,
            level_gap=level_gap,
            severity=severity,
            gap_description=gap_description,
            self_assessment=department_status.self_assessment,
            check_points=clause.check_points,
            keywords=clause.keywords,
        )

    def analyze_batch(
        self, clauses: list[Clause], statuses: list[DepartmentStatus]
    ) -> list[GapResult]:
        """
        批量分析多个条款的差距

        Args:
            clauses: 评审条款列表
            statuses: 科室现状列表

        Returns:
            GapResult列表
        """
        # 构建条款ID到条款的映射
        clause_map = {c.id: c for c in clauses}

        # 构建现状数据映射
        status_map = {s.clause_id: s for s in statuses}

        results = []
        for clause_id, clause in clause_map.items():
            status = status_map.get(clause_id)
            if status:
                result = self.analyze(clause, status)
            else:
                # 没有科室现状数据的条款，视为未自评
                result = self._create_no_assessment_result(clause)
            results.append(result)

        self._results = results
        return results

    def _create_no_assessment_result(self, clause: Clause) -> GapResult:
        """创建未自评条款的差距结果"""
        return GapResult(
            clause_id=clause.id,
            clause_name=clause.name,
            category=clause.category,
            required_level=clause.required_level,
            current_level="未自评",
            level_gap=LEVEL_PRIORITY.get(clause.required_level, 3),
            severity=Severity.MODERATE,
            gap_description=f"条款【{clause.name}】尚未进行自评，建议尽快完成自评工作。",
            self_assessment="",
            check_points=clause.check_points,
            keywords=clause.keywords,
        )

    def _generate_gap_description(
        self,
        clause: Clause,
        department_status: DepartmentStatus,
        level_gap: int,
        severity: Severity,
    ) -> str:
        """生成差距描述文本"""
        clause_name = clause.name
        required = clause.required_level
        current = department_status.current_level

        if level_gap <= 0:
            if level_gap == 0:
                return f"条款【{clause_name}】已达标（要求等级：{required}，当前等级：{current}）。{department_status.self_assessment}"
            else:
                return f"条款【{clause_name}】已超额完成（要求等级：{required}，当前等级：{current}）。{department_status.self_assessment}"

        severity_text = severity.value
        gap_text = f"差距 {level_gap} 个等级（要求：{required}，当前：{current}）"

        # 结合自评说明
        self_assessment = department_status.self_assessment
        if self_assessment:
            gap_text += f"。自评情况：{self_assessment}"

        return f"条款【{clause_name}】{severity_text}不足。{gap_text}。建议优先改进。"

    def get_gap_summary(self) -> dict:
        """获取差距分析汇总"""
        if not self._results:
            return {
                "total": 0,
                "compliant": 0,
                "non_compliant": 0,
                "severe": 0,
                "moderate": 0,
                "slight": 0,
                "none": 0,
                "compliance_rate": "0%",
            }

        total = len(self._results)
        compliant = sum(1 for r in self._results if r.is_compliant())
        non_compliant = total - compliant
        severe = sum(1 for r in self._results if r.is_severe())
        moderate = sum(1 for r in self._results if r.is_moderate())

        compliance_rate = f"{compliant * 100 // total}%" if total > 0 else "0%"

        return {
            "total": total,
            "compliant": compliant,
            "non_compliant": non_compliant,
            "severe": severe,
            "moderate": moderate,
            "slight": 0,
            "none": compliant,
            "compliance_rate": compliance_rate,
        }

    def get_results(self) -> list[GapResult]:
        """获取所有分析结果"""
        return list(self._results)

    def get_severe_gaps(self) -> list[GapResult]:
        """获取严重差距列表"""
        return [r for r in self._results if r.is_severe()]

    def get_moderate_gaps(self) -> list[GapResult]:
        """获取中等差距列表"""
        return [r for r in self._results if r.is_moderate()]

    def get_compliant_items(self) -> list[GapResult]:
        """获取达标项目列表"""
        return [r for r in self._results if r.is_compliant()]
