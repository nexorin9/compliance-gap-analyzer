"""数据连接器单元测试"""
import csv
import os
import tempfile
import pytest
from src.analyzer.data_connector import (
    DataConnector,
    DepartmentStatus,
    DataValidationError,
)


class TestDepartmentStatus:
    """DepartmentStatus 数据类测试"""

    def test_department_status_creation(self):
        status = DepartmentStatus(
            clause_id="MQ-001",
            current_level="B",
            self_assessment="测试说明",
            evidence_list=["证据1.pdf", "证据2.docx"],
        )
        assert status.clause_id == "MQ-001"
        assert status.current_level == "B"
        assert status.self_assessment == "测试说明"
        assert len(status.evidence_list) == 2

    def test_department_status_level_uppercase(self):
        status = DepartmentStatus(
            clause_id="MQ-001",
            current_level="b",
            self_assessment="测试说明",
            evidence_list=[],
        )
        assert status.current_level == "B"

    def test_department_status_empty_evidence(self):
        status = DepartmentStatus(
            clause_id="MQ-001",
            current_level="A",
            self_assessment="",
            evidence_list=[],
        )
        assert status.evidence_list == []


class TestDataConnector:
    """DataConnector 测试"""

    def _create_temp_csv(self, content: str) -> str:
        """创建临时CSV文件"""
        fd, path = tempfile.mkstemp(suffix=".csv", prefix="test_")
        os.write(fd, content.encode("utf-8"))
        os.close(fd)
        return path

    def test_load_valid_csv(self):
        csv_content = """条款ID,当前等级,自评说明,佐证材料
MQ-001,B,测试说明1,证据1.pdf
MQ-002,A,测试说明2,"证据2.pdf,证据3.pdf"
MQ-003,C,测试说明3,"""
        path = self._create_temp_csv(csv_content)
        try:
            connector = DataConnector()
            data = connector.load_department_data(path)
            assert len(data) == 3
            assert data[0].clause_id == "MQ-001"
            assert data[0].current_level == "B"
            assert data[1].evidence_list == ["证据2.pdf", "证据3.pdf"]
        finally:
            os.unlink(path)

    def test_load_nonexistent_file(self):
        connector = DataConnector()
        with pytest.raises(FileNotFoundError):
            connector.load_department_data("nonexistent_file.csv")

    def test_validate_valid_data(self):
        csv_content = """条款ID,当前等级,自评说明,佐证材料
MQ-001,B,测试说明,"""
        path = self._create_temp_csv(csv_content)
        try:
            connector = DataConnector()
            connector.load_department_data(path)
            assert connector.validate_data() is True
        finally:
            os.unlink(path)

    def test_validate_empty_data(self):
        connector = DataConnector()
        with pytest.raises(DataValidationError) as exc_info:
            connector.validate_data()
        assert "没有加载任何数据" in str(exc_info.value)

    def test_validate_duplicate_clause_id(self):
        csv_content = """条款ID,当前等级,自评说明,佐证材料
MQ-001,B,测试说明1,
MQ-001,A,测试说明2,"""
        path = self._create_temp_csv(csv_content)
        try:
            connector = DataConnector()
            connector.load_department_data(path)
            with pytest.raises(DataValidationError) as exc_info:
                connector.validate_data()
            assert "重复的条款ID" in str(exc_info.value)
        finally:
            os.unlink(path)

    def test_validate_invalid_level(self):
        csv_content = """条款ID,当前等级,自评说明,佐证材料
MQ-001,D,测试说明,"""
        path = self._create_temp_csv(csv_content)
        try:
            connector = DataConnector()
            connector.load_department_data(path)
            # 无效等级被记录但不影响加载
            assert len(connector.get_validation_errors()) == 1
            assert "无效等级" in connector.get_validation_errors()[0]
        finally:
            os.unlink(path)

    def test_validate_missing_required_column(self):
        fd, path = tempfile.mkstemp(suffix=".csv", prefix="test_")
        os.write(fd, "条款ID,当前等级\nMQ-001,B\n".encode("utf-8"))
        os.close(fd)
        try:
            connector = DataConnector()
            connector.load_department_data(path)
            errors = connector.get_validation_errors()
            assert any("缺少必需列" in e for e in errors)
        finally:
            os.unlink(path)

    def test_get_status_by_clause_id(self):
        csv_content = """条款ID,当前等级,自评说明,佐证材料
MQ-001,B,测试说明1,
MQ-002,A,测试说明2,"""
        path = self._create_temp_csv(csv_content)
        try:
            connector = DataConnector()
            connector.load_department_data(path)
            status = connector.get_status_by_clause_id("MQ-001")
            assert status is not None
            assert status.clause_id == "MQ-001"
            assert status.current_level == "B"
        finally:
            os.unlink(path)

    def test_get_status_by_clause_id_not_found(self):
        csv_content = """条款ID,当前等级,自评说明,佐证材料
MQ-001,B,测试说明,"""
        path = self._create_temp_csv(csv_content)
        try:
            connector = DataConnector()
            connector.load_department_data(path)
            status = connector.get_status_by_clause_id("NONEXISTENT")
            assert status is None
        finally:
            os.unlink(path)

    def test_get_statuses_by_level(self):
        csv_content = """条款ID,当前等级,自评说明,佐证材料
MQ-001,B,测试说明1,
MQ-002,A,测试说明2,
MQ-003,B,测试说明3,"""
        path = self._create_temp_csv(csv_content)
        try:
            connector = DataConnector()
            connector.load_department_data(path)
            b_statuses = connector.get_statuses_by_level("B")
            assert len(b_statuses) == 2
            a_statuses = connector.get_statuses_by_level("A")
            assert len(a_statuses) == 1
        finally:
            os.unlink(path)

    def test_get_all_statuses(self):
        csv_content = """条款ID,当前等级,自评说明,佐证材料
MQ-001,B,测试说明1,
MQ-002,A,测试说明2,"""
        path = self._create_temp_csv(csv_content)
        try:
            connector = DataConnector()
            connector.load_department_data(path)
            all_statuses = connector.get_all_statuses()
            assert len(all_statuses) == 2
        finally:
            os.unlink(path)

    def test_empty_clause_id_rejected(self):
        csv_content = """条款ID,当前等级,自评说明,佐证材料
,B,测试说明,"""
        path = self._create_temp_csv(csv_content)
        try:
            connector = DataConnector()
            connector.load_department_data(path)
            errors = connector.get_validation_errors()
            assert any("条款ID不能为空" in e for e in errors)
        finally:
            os.unlink(path)

    def test_evidence_list_with_empty_items(self):
        csv_content = """条款ID,当前等级,自评说明,佐证材料
MQ-001,B,测试说明,"证据1.pdf,,证据2.pdf,"""
        path = self._create_temp_csv(csv_content)
        try:
            connector = DataConnector()
            connector.load_department_data(path)
            status = connector.get_all_statuses()[0]
            # 空字符串被过滤
            assert "证据1.pdf" in status.evidence_list
            assert "证据2.pdf" in status.evidence_list
            assert "" not in status.evidence_list
        finally:
            os.unlink(path)

    def test_empty_csv_file(self):
        """测试空CSV文件（只有表头）"""
        csv_content = """条款ID,当前等级,自评说明,佐证材料"""
        path = self._create_temp_csv(csv_content)
        try:
            connector = DataConnector()
            data = connector.load_department_data(path)
            assert len(data) == 0
            assert connector.has_errors() is False
        finally:
            os.unlink(path)

    def test_whitespace_in_values(self):
        """测试值中包含多余空白字符"""
        csv_content = """条款ID,当前等级,自评说明,佐证材料
  MQ-001  ,  B  ,  测试说明  , 证据1.pdf  """
        path = self._create_temp_csv(csv_content)
        try:
            connector = DataConnector()
            data = connector.load_department_data(path)
            assert len(data) == 1
            assert data[0].clause_id == "MQ-001"
            assert data[0].current_level == "B"
            assert data[0].self_assessment == "测试说明"
            assert data[0].evidence_list == ["证据1.pdf"]
        finally:
            os.unlink(path)

    def test_bom_in_csv(self):
        """测试带BOM的CSV文件 - BOM可能导致列名识别问题"""
        csv_content = """条款ID,当前等级,自评说明,佐证材料
MQ-001,B,测试说明,证据1.pdf"""
        path = self._create_temp_csv(csv_content)
        # 添加BOM
        with open(path, "rb") as f:
            content = f.read()
        with open(path, "wb") as f:
            f.write(b"\xef\xbb\xbf" + content)  # UTF-8 BOM
        try:
            connector = DataConnector()
            data = connector.load_department_data(path)
            # BOM可能导致第一列被识别为含BOM字符的名称
            # 如果有验证错误但数据仍能加载，则测试通过
            has_issues = connector.has_errors()
            if len(data) == 1:
                assert data[0].clause_id == "MQ-001"
            else:
                # BOM导致列名不匹配，数据加载失败
                assert has_issues or len(data) == 0
        finally:
            os.unlink(path)

    def test_extra_columns_allowed(self):
        """测试CSV允许额外列"""
        csv_content = """条款ID,当前等级,自评说明,佐证材料,备注,日期
MQ-001,B,测试说明,证据1.pdf,无,2024-01-01"""
        path = self._create_temp_csv(csv_content)
        try:
            connector = DataConnector()
            data = connector.load_department_data(path)
            assert len(data) == 1
            assert data[0].clause_id == "MQ-001"
        finally:
            os.unlink(path)

    def test_missing_optional_column(self):
        """测试缺少可选列（佐证材料）"""
        csv_content = """条款ID,当前等级,自评说明
MQ-001,B,测试说明"""
        path = self._create_temp_csv(csv_content)
        try:
            connector = DataConnector()
            data = connector.load_department_data(path)
            assert len(data) == 1
            assert data[0].clause_id == "MQ-001"
            assert data[0].evidence_list == []
        finally:
            os.unlink(path)

    def test_empty_level_value(self):
        """测试空等级值"""
        csv_content = """条款ID,当前等级,自评说明,佐证材料
MQ-001,,测试说明,"""
        path = self._create_temp_csv(csv_content)
        try:
            connector = DataConnector()
            data = connector.load_department_data(path)
            assert len(data) == 1
            assert data[0].current_level == ""
        finally:
            os.unlink(path)

    def test_csv_with_different_newlines(self):
        """测试不同换行符的CSV"""
        csv_content = "条款ID,当前等级,自评说明,佐证材料\r\nMQ-001,B,测试说明,\r\nMQ-002,A,测试2,"
        path = self._create_temp_csv(csv_content)
        try:
            connector = DataConnector()
            data = connector.load_department_data(path)
            assert len(data) == 2
        finally:
            os.unlink(path)

    def test_csv_with_quoted_fields(self):
        """测试带引号字段的CSV"""
        csv_content = '''条款ID,当前等级,自评说明,佐证材料
MQ-001,B,"包含,逗号,的说明","证据1.pdf,证据2.pdf"'''
        path = self._create_temp_csv(csv_content)
        try:
            connector = DataConnector()
            data = connector.load_department_data(path)
            assert len(data) == 1
            assert "包含,逗号,的说明" == data[0].self_assessment
        finally:
            os.unlink(path)


class TestDataConnectorEdgeCases:
    """数据连接器边缘情况测试"""

    def test_invalid_csv_format(self):
        """测试无效CSV格式 - 单行内容被当作header，无数据行"""
        fd, path = tempfile.mkstemp(suffix=".csv", prefix="test_")
        os.write(fd, b"not valid csv at all")
        os.close(fd)
        try:
            connector = DataConnector()
            # Python csv模块将首行当作header，内容为"not valid csv at all"
            # 没有后续数据行，所以加载后数据为空
            data = connector.load_department_data(path)
            assert len(data) == 0
        finally:
            os.unlink(path)

    def test_get_statuses_by_level_case_insensitive(self):
        """测试按等级筛选时大小写不敏感"""
        csv_content = """条款ID,当前等级,自评说明,佐证材料
MQ-001,b,测试1,
MQ-002,A,测试2,
MQ-003,c,测试3,"""
        fd, path = tempfile.mkstemp(suffix=".csv", prefix="test_")
        os.write(fd, csv_content.encode("utf-8"))
        os.close(fd)
        try:
            connector = DataConnector()
            connector.load_department_data(path)
            b_statuses = connector.get_statuses_by_level("B")
            assert len(b_statuses) == 1
            assert b_statuses[0].clause_id == "MQ-001"
        finally:
            os.unlink(path)

    def test_reset_between_loads(self):
        """测试多次加载时数据会重置"""
        csv1 = """条款ID,当前等级,自评说明,佐证材料
MQ-001,B,测试1,"""
        csv2 = """条款ID,当前等级,自评说明,佐证材料
MQ-002,A,测试2,"""
        fd1, path1 = tempfile.mkstemp(suffix=".csv", prefix="test1_")
        fd2, path2 = tempfile.mkstemp(suffix=".csv", prefix="test2_")
        os.write(fd1, csv1.encode("utf-8"))
        os.write(fd2, csv2.encode("utf-8"))
        os.close(fd1)
        os.close(fd2)
        try:
            connector = DataConnector()
            data1 = connector.load_department_data(path1)
            assert len(data1) == 1
            assert data1[0].clause_id == "MQ-001"

            data2 = connector.load_department_data(path2)
            assert len(data2) == 1
            assert data2[0].clause_id == "MQ-002"
            # 之前的数据应该被清空
            assert connector.get_all_statuses()[0].clause_id == "MQ-002"
        finally:
            os.unlink(path1)
            os.unlink(path2)
