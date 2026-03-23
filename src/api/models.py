"""API数据模型 - 使用Pydantic定义所有API请求/响应数据模型"""
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


# ==================== 枚举类型 ====================


class SeverityLevel(str, Enum):
    """严重程度枚举"""
    NONE = "无差距"
    SLIGHT = "轻微"
    MODERATE = "中等"
    SEVERE = "严重"


class LevelEnum(str, Enum):
    """等级枚举"""
    A = "A"
    B = "B"
    C = "C"


# ==================== 条款相关模型 ====================


class ClauseBase(BaseModel):
    """条款基础模型"""
    id: str = Field(..., description="条款ID，如 ylzl-001")
    name: str = Field(..., description="条款名称")
    category: str = Field(..., description="类别ID，如 ylzl, hlgl, ygkz, yzgl")
    required_level: LevelEnum = Field(..., description="要求等级（A/B/C）")
    keywords: list[str] = Field(default_factory=list, description="关键词列表")
    check_points: list[str] = Field(default_factory=list, description="检查要点列表")


class ClauseResponse(ClauseBase):
    """条款响应模型"""
    pass


class ClauseDetailResponse(ClauseBase):
    """条款详情响应模型"""
    category_name: str = Field(default="", description="类别名称")


class CategoryResponse(BaseModel):
    """类别响应模型"""
    id: str = Field(..., description="类别ID")
    name: str = Field(..., description="类别名称")
    description: str = Field(default="", description="类别描述")


# ==================== 差距分析相关模型 ====================


class GapResultBase(BaseModel):
    """差距结果基础模型"""
    clause_id: str = Field(..., description="条款ID")
    clause_name: str = Field(..., description="条款名称")
    category: str = Field(..., description="类别")
    required_level: LevelEnum = Field(..., description="要求等级")
    current_level: str = Field(..., description="当前等级")
    level_gap: int = Field(..., description="等级差距（正数表示不足）")
    severity: SeverityLevel = Field(..., description="严重程度")
    gap_description: str = Field(..., description="差距描述")
    is_compliant: bool = Field(..., description="是否达标")


class GapResultResponse(GapResultBase):
    """差距结果响应模型"""
    pass


class GapResultDetailResponse(GapResultBase):
    """差距结果详情响应模型（含完整字段）"""
    self_assessment: str = Field(default="", description="科室自评说明")
    check_points: list[str] = Field(default_factory=list, description="检查要点")
    keywords: list[str] = Field(default_factory=list, description="关键词")


# ==================== 报告相关模型 ====================


class ReportMetadata(BaseModel):
    """报告元数据"""
    title: str = Field(default="等级评审合规差距分析报告", description="报告标题")
    department: str = Field(default="未知科室", description="科室名称")
    analysis_date: str = Field(default="", description="分析日期时间")
    total_clauses: int = Field(default=0, description="总条款数")
    compliant_count: int = Field(default=0, description="达标数")
    non_compliant_count: int = Field(default=0, description="差距数")
    compliance_rate: str = Field(default="0%", description="达标率")
    generated_by: str = Field(default="compliance-gap-analyzer", description="生成工具")
    version: str = Field(default="1.0.0", description="版本号")


class PriorityFixItem(BaseModel):
    """优先修复项"""
    clause_id: str = Field(..., description="条款ID")
    clause_name: str = Field(..., description="条款名称")
    category: str = Field(..., description="类别")
    severity: SeverityLevel = Field(..., description="严重程度")
    priority_score: float = Field(..., description="优先级评分")
    estimated_hours: float = Field(default=0.0, description="预估工时（小时）")
    required_resources: list[str] = Field(default_factory=list, description="所需资源")
    repair_steps: list[str] = Field(default_factory=list, description="修复步骤")


class CategorizedGap(BaseModel):
    """分类差距项"""
    clause_id: str = Field(..., description="条款ID")
    clause_name: str = Field(..., description="条款名称")
    category: str = Field(..., description="类别")
    required_level: LevelEnum = Field(..., description="要求等级")
    current_level: str = Field(..., description="当前等级")
    severity: SeverityLevel = Field(..., description="严重程度")
    gap_description: str = Field(..., description="差距描述")
    priority_score: float = Field(default=0.0, description="优先级评分")
    repair_steps: list[str] = Field(default_factory=list, description="修复步骤")
    estimated_hours: float = Field(default=0.0, description="预估工时")
    required_resources: list[str] = Field(default_factory=list, description="所需资源")
    detailed_description: str = Field(default="", description="详细描述")


class CategorySummary(BaseModel):
    """分类汇总"""
    category: str = Field(..., description="类别")
    total: int = Field(default=0, description="总数")
    compliant: int = Field(default=0, description="达标数")
    non_compliant: int = Field(default=0, description="差距数")
    severe: int = Field(default=0, description="严重数")
    moderate: int = Field(default=0, description="中等数")


class ReportSummary(BaseModel):
    """报告摘要"""
    total: int = Field(default=0, description="总条款数")
    compliant: int = Field(default=0, description="达标数")
    non_compliant: int = Field(default=0, description="差距数")
    severe: int = Field(default=0, description="严重差距数")
    moderate: int = Field(default=0, description="中等差距数")
    compliance_rate: str = Field(default="0%", description="达标率")
    category_summary: dict[str, dict[str, int]] = Field(
        default_factory=dict, description="分类汇总"
    )


class ReportResponse(BaseModel):
    """完整报告响应"""
    report_id: str = Field(..., description="报告ID")
    department: str = Field(..., description="科室名称")
    created_at: Optional[str] = Field(default=None, description="创建时间")
    metadata: ReportMetadata = Field(..., description="报告元数据")
    categorized_gaps: list[CategorizedGap] = Field(default_factory=list, description="分类差距列表")
    priority_fix_list: list[PriorityFixItem] = Field(default_factory=list, description="优先修复列表")
    category_summary: dict[str, dict[str, int]] = Field(default_factory=dict, description="分类汇总")


# ==================== 分析相关模型 ====================


class AnalyzeRequest(BaseModel):
    """分析请求模型（用于API内部，或与file+form配合使用说明）"""
    department: str = Field(default="科室自评", description="科室名称")
    use_llm: bool = Field(default=False, description="是否使用LLM深度分析")


class AnalyzeResponse(BaseModel):
    """分析响应模型"""
    report_id: str = Field(..., description="报告ID")
    department: str = Field(..., description="科室名称")
    summary: ReportSummary = Field(..., description="分析摘要")
    message: str = Field(default="", description="提示信息")


# ==================== 错误响应 ====================


class ErrorResponse(BaseModel):
    """错误响应模型"""
    error: str = Field(..., description="错误类型")
    detail: str = Field(default="", description="错误详情")


# ==================== 健康检查 ====================


class HealthResponse(BaseModel):
    """健康检查响应"""
    status: str = Field(default="ok", description="服务状态")
    service: str = Field(default="compliance-gap-analyzer", description="服务名称")
    version: str = Field(default="1.0.0", description="版本号")


# ==================== 列表项响应 ====================


class ReportListItem(BaseModel):
    """报告列表项"""
    report_id: str = Field(..., description="报告ID")
    department: str = Field(..., description="科室名称")
    created_at: str = Field(..., description="创建时间")
    metadata: ReportMetadata = Field(..., description="报告元数据")
