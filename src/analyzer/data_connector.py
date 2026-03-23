"""数据连接器 - 支持从CSV导入科室现状数据，验证数据格式，提供统一的数据访问接口"""
import csv
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class DepartmentStatus:
    """科室现状数据结构"""
    clause_id: str
    current_level: str
    self_assessment: str
    evidence_list: list[str] = field(default_factory=list)

    def __post_init__(self):
        """规范化当前等级为大写"""
        if self.current_level:
            self.current_level = self.current_level.strip().upper()
        if self.self_assessment:
            self.self_assessment = self.self_assessment.strip()
        if self.evidence_list:
            self.evidence_list = [e.strip() for e in self.evidence_list if e.strip()]


class DataValidationError(Exception):
    """数据验证异常"""
    pass


class DataConnector:
    """数据连接器 - 支持从CSV导入科室现状数据，验证数据格式，提供统一的数据访问接口"""

    REQUIRED_COLUMNS = {"条款ID", "当前等级", "自评说明"}
    VALID_LEVELS = {"A", "B", "C"}

    def __init__(self):
        self._data: list[DepartmentStatus] = []
        self._validation_errors: list[str] = []

    def load_department_data(self, csv_path: str) -> list[DepartmentStatus]:
        """
        从CSV文件加载科室现状数据

        Args:
            csv_path: CSV文件路径

        Returns:
            DepartmentStatus列表

        Raises:
            DataValidationError: 数据格式验证失败
            FileNotFoundError: 文件不存在
        """
        path = Path(csv_path)
        if not path.exists():
            raise FileNotFoundError(f"CSV文件不存在: {csv_path}")

        self._data = []
        self._validation_errors = []

        try:
            with open(path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row_num, row in enumerate(reader, start=2):
                    status = self._parse_row(row, row_num)
                    if status:
                        self._data.append(status)
        except csv.Error as e:
            raise DataValidationError(f"CSV解析错误: {e}")

        return self._data

    def _parse_row(self, row: dict, row_num: int) -> Optional[DepartmentStatus]:
        """解析单行数据"""
        # 检查必需列
        missing_cols = self.REQUIRED_COLUMNS - set(row.keys())
        if missing_cols:
            self._validation_errors.append(f"行{row_num}: 缺少必需列 {missing_cols}")
            return None

        clause_id = row.get("条款ID", "").strip()
        current_level = row.get("当前等级", "").strip().upper()
        self_assessment = row.get("自评说明", "").strip()
        evidence_raw = row.get("佐证材料", "").strip()

        # 验证条款ID
        if not clause_id:
            self._validation_errors.append(f"行{row_num}: 条款ID不能为空")
            return None

        # 验证等级
        if current_level and current_level not in self.VALID_LEVELS:
            self._validation_errors.append(
                f"行{row_num}: 无效等级 '{current_level}'，有效值为 A/B/C"
            )
            return None

        # 解析佐证材料（逗号分隔）
        evidence_list = []
        if evidence_raw:
            evidence_list = [e.strip() for e in evidence_raw.split(",") if e.strip()]

        return DepartmentStatus(
            clause_id=clause_id,
            current_level=current_level,
            self_assessment=self_assessment,
            evidence_list=evidence_list,
        )

    def validate_data(self) -> bool:
        """
        验证已加载的数据

        Returns:
            验证是否通过

        Raises:
            DataValidationError: 验证失败时抛出
        """
        errors = self._validation_errors.copy()

        # 检查是否有数据
        if not self._data:
            errors.append("没有加载任何数据")

        # 检查重复条款ID
        seen_ids = set()
        for status in self._data:
            if status.clause_id in seen_ids:
                errors.append(f"重复的条款ID: {status.clause_id}")
            seen_ids.add(status.clause_id)

        if errors:
            error_msg = "数据验证失败:\n" + "\n".join(f"  - {e}" for e in errors)
            raise DataValidationError(error_msg)

        return True

    def get_status_by_clause_id(self, clause_id: str) -> Optional[DepartmentStatus]:
        """根据条款ID获取科室现状"""
        for status in self._data:
            if status.clause_id == clause_id:
                return status
        return None

    def get_all_statuses(self) -> list[DepartmentStatus]:
        """获取所有科室现状数据"""
        return list(self._data)

    def get_statuses_by_level(self, level: str) -> list[DepartmentStatus]:
        """按当前等级筛选"""
        level = level.upper()
        return [s for s in self._data if s.current_level == level]

    def get_validation_errors(self) -> list[str]:
        """获取验证错误列表（不抛出异常）"""
        return list(self._validation_errors)

    def has_errors(self) -> bool:
        """检查是否有验证错误"""
        return len(self._validation_errors) > 0
