"""FastAPI REST API - 提供条款查询、差距分析、报告生成接口"""
import uuid
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Optional
import sys

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from src.analyzer.clause_parser import ClauseParser  # noqa: E402
from src.analyzer.data_connector import DataConnector  # noqa: E402
from src.analyzer.gap_engine import GapEngine  # noqa: E402
from src.analyzer.gap_llm_analyzer import GapLLMAnalyzer  # noqa: E402
from src.analyzer.report_generator import ReportGenerator  # noqa: E402


# 默认数据路径
DEFAULT_STANDARDS_JSON = str(project_root / "data" / "standards" / "grade_评审条款.json")

# 内存中的报告存储（生产环境应使用数据库）
_reports_store: dict[str, dict[str, Any]] = {}

# 全局条款解析器（延迟加载）
_clause_parser: Optional[ClauseParser] = None


def get_clause_parser() -> ClauseParser:
    """获取或创建条款解析器（单例）"""
    global _clause_parser
    if _clause_parser is None:
        _clause_parser = ClauseParser()
        _clause_parser.load_standards(DEFAULT_STANDARDS_JSON)
    return _clause_parser


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理 - 启动时初始化资源"""
    # 启动时加载条款数据
    get_clause_parser()
    yield
    # 关闭时清理资源（如果有）


# 创建 FastAPI 应用
app = FastAPI(
    title="等级评审合规差距分析 API",
    description="""
## 功能说明

提供等级评审合规差距分析的 RESTful API 接口：

- **条款管理**：查询评审条款、支持按类别/等级筛选
- **差距分析**：上传科室现状CSV，分析与条款的差距
- **报告生成**：获取分析报告，支持多种格式

## 使用示例

1. 查询条款列表：
   ```
   GET /standards
   GET /standards?category=ylzl
   ```

2. 获取单个条款详情：
   ```
   GET /standards/ylzl-001
   ```

3. 分析差距：
   ```
   POST /analyze
   Content-Type: multipart/form-data

   file: 科室现状.csv
   department: 呼吸内科
   use_llm: false
   ```

4. 获取报告：
   ```
   GET /reports/{report_id}
   ```
    """,
    version="1.0.0",
    lifespan=lifespan,
)

# 添加 CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==================== 数据模型 ====================

class ClauseResponse:
    """条款响应模型"""
    def __init__(self, id: str, name: str, category: str, required_level: str,
                 keywords: list[str], check_points: list[str]):
        self.id = id
        self.name = name
        self.category = category
        self.required_level = required_level
        self.keywords = keywords
        self.check_points = check_points

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category,
            "required_level": self.required_level,
            "keywords": self.keywords,
            "check_points": self.check_points,
        }


class ClauseDetailResponse(ClauseResponse):
    """条款详情响应模型"""
    def __init__(self, id: str, name: str, category: str, required_level: str,
                 keywords: list[str], check_points: list[str], category_name: str = ""):
        super().__init__(id, name, category, required_level, keywords, check_points)
        self.category_name = category_name

    def to_dict(self) -> dict[str, Any]:
        result = super().to_dict()
        result["category_name"] = self.category_name
        return result


class GapResultResponse:
    """差距结果响应模型"""
    def __init__(self, clause_id: str, clause_name: str, category: str,
                 required_level: str, current_level: str, level_gap: int,
                 severity: str, gap_description: str, is_compliant: bool):
        self.clause_id = clause_id
        self.clause_name = clause_name
        self.category = category
        self.required_level = required_level
        self.current_level = current_level
        self.level_gap = level_gap
        self.severity = severity
        self.gap_description = gap_description
        self.is_compliant = is_compliant

    def to_dict(self) -> dict[str, Any]:
        return {
            "clause_id": self.clause_id,
            "clause_name": self.clause_name,
            "category": self.category,
            "required_level": self.required_level,
            "current_level": self.current_level,
            "level_gap": self.level_gap,
            "severity": self.severity,
            "gap_description": self.gap_description,
            "is_compliant": self.is_compliant,
        }


class ReportMetadataResponse:
    """报告元数据响应"""
    def __init__(self, title: str, department: str, analysis_date: str,
                 total_clauses: int, compliant_count: int, non_compliant_count: int,
                 compliance_rate: str):
        self.title = title
        self.department = department
        self.analysis_date = analysis_date
        self.total_clauses = total_clauses
        self.compliant_count = compliant_count
        self.non_compliant_count = non_compliant_count
        self.compliance_rate = compliance_rate

    def to_dict(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "department": self.department,
            "analysis_date": self.analysis_date,
            "total_clauses": self.total_clauses,
            "compliant_count": self.compliant_count,
            "non_compliant_count": self.non_compliant_count,
            "compliance_rate": self.compliance_rate,
        }


class CategorizedGapResponse:
    """分类差距项响应"""
    def __init__(self, clause_id: str, clause_name: str, category: str,
                 required_level: str, current_level: str, severity: str,
                 gap_description: str, priority_score: float,
                 repair_steps: list[str], estimated_hours: float,
                 required_resources: list[str], detailed_description: str):
        self.clause_id = clause_id
        self.clause_name = clause_name
        self.category = category
        self.required_level = required_level
        self.current_level = current_level
        self.severity = severity
        self.gap_description = gap_description
        self.priority_score = priority_score
        self.repair_steps = repair_steps
        self.estimated_hours = estimated_hours
        self.required_resources = required_resources
        self.detailed_description = detailed_description

    def to_dict(self) -> dict[str, Any]:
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


class CategorySummaryResponse:
    """分类汇总响应"""
    def __init__(self, category: str, total: int, compliant: int,
                 non_compliant: int, severe: int, moderate: int):
        self.category = category
        self.total = total
        self.compliant = compliant
        self.non_compliant = non_compliant
        self.severe = severe
        self.moderate = moderate

    def to_dict(self) -> dict[str, Any]:
        return {
            "category": self.category,
            "total": self.total,
            "compliant": self.compliant,
            "non_compliant": self.non_compliant,
            "severe": self.severe,
            "moderate": self.moderate,
        }


class AnalyzeResponse:
    """分析响应"""
    def __init__(self, report_id: str, department: str, summary: dict[str, Any]):
        self.report_id = report_id
        self.department = department
        self.summary = summary

    def to_dict(self) -> dict[str, Any]:
        return {
            "report_id": self.report_id,
            "department": self.department,
            "summary": self.summary,
        }


class ReportResponse:
    """完整报告响应"""
    def __init__(self, report_id: str, metadata: dict[str, Any],
                 categorized_gaps: list[dict[str, Any]],
                 category_summary: dict[str, Any]):
        self.report_id = report_id
        self.metadata = metadata
        self.categorized_gaps = categorized_gaps
        self.category_summary = category_summary

    def to_dict(self) -> dict[str, Any]:
        return {
            "report_id": self.report_id,
            "metadata": self.metadata,
            "categorized_gaps": self.categorized_gaps,
            "category_summary": self.category_summary,
        }


class ErrorResponse:
    """错误响应"""
    def __init__(self, error: str, detail: str = ""):
        self.error = error
        self.detail = detail

    def to_dict(self) -> dict[str, Any]:
        result = {"error": self.error}
        if self.detail:
            result["detail"] = self.detail
        return result


# ==================== API 端点 ====================

@app.get("/", tags=["健康检查"])
async def root():
    """API健康检查"""
    return {"status": "ok", "service": "compliance-gap-analyzer", "version": "1.0.0"}


@app.get("/standards", response_model=list[dict[str, Any]], tags=["条款管理"])
async def list_standards(
    category: Optional[str] = Query(None, description="按类别ID筛选（如: ylzl, hlgl, ygkz, yzgl）"),
    level: Optional[str] = Query(None, description="按要求等级筛选（A/B/C）"),
    keyword: Optional[str] = Query(None, description="按关键词搜索"),
):
    """
    获取评审条款列表

    - **category**: 按类别ID筛选
    - **level**: 按要求等级筛选（A/B/C）
    - **keyword**: 按关键词搜索（搜索名称、关键词、检查要点）
    """
    parser = get_clause_parser()

    clauses = parser.get_all_clauses()

    # 应用筛选
    if category:
        clauses = [c for c in clauses if c.category == category]

    if level:
        level = level.upper()
        clauses = [c for c in clauses if c.required_level == level]

    if keyword:
        clauses = parser.search_clauses(keyword)

    # 转换响应
    return [
        ClauseResponse(
            id=c.id,
            name=c.name,
            category=c.category,
            required_level=c.required_level,
            keywords=c.keywords,
            check_points=c.check_points,
        ).to_dict()
        for c in clauses
    ]


@app.get("/standards/categories", response_model=list[dict[str, str]], tags=["条款管理"])
async def list_categories():
    """获取所有条款类别"""
    parser = get_clause_parser()
    categories = parser.get_categories()

    return [
        {"id": c.id, "name": c.name, "description": c.description}
        for c in categories
    ]


@app.get("/standards/{clause_id}", response_model=dict[str, Any], tags=["条款管理"])
async def get_standard(clause_id: str):
    """
    获取单个条款详情

    - **clause_id**: 条款ID（如: ylzl-001）
    """
    parser = get_clause_parser()

    clause = parser.get_clause_by_id(clause_id)
    if not clause:
        raise HTTPException(status_code=404, detail=f"条款 '{clause_id}' 不存在")

    # 获取类别名称
    categories = parser.get_categories()
    category_map = {c.id: c.name for c in categories}
    category_name = category_map.get(clause.category, clause.category)

    return ClauseDetailResponse(
        id=clause.id,
        name=clause.name,
        category=clause.category,
        required_level=clause.required_level,
        keywords=clause.keywords,
        check_points=clause.check_points,
        category_name=category_name,
    ).to_dict()


@app.post("/analyze", response_model=dict[str, Any], tags=["差距分析"])
async def analyze_gaps(
    file: UploadFile = File(..., description="科室现状CSV文件"),
    department: str = Form("科室自评", description="科室名称"),
    use_llm: bool = Form(False, description="是否使用LLM进行深度分析"),
):
    """
    上传科室现状CSV并分析差距

    CSV文件格式要求：
    - 必须包含列：条款ID, 当前等级, 自评说明
    - 可选列：佐证材料

    **示例**：
    ```bash
    curl -X POST "http://localhost:8000/analyze" \\
         -F "file=@科室现状.csv" \\
         -F "department=呼吸内科" \\
         -F "use_llm=false"
    ```
    """
    # 验证文件类型
    if not file.filename or not file.filename.endswith('.csv'):
        raise HTTPException(status_code=400, detail="只支持CSV文件格式")

    # 读取CSV内容
    try:
        content = await file.read()
        # 保存到临时文件
        import tempfile
        with tempfile.NamedTemporaryFile(mode='wb', suffix='.csv', delete=False) as tmp:
            tmp.write(content)
            tmp_path = tmp.name
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"读取文件失败: {str(e)}")

    try:
        # 1. 加载条款数据
        parser = get_clause_parser()
        standards_data = parser.get_data()
        if standards_data is None:
            parser.load_standards(DEFAULT_STANDARDS_JSON)
            standards_data = parser.get_data()

        # 2. 加载科室现状数据
        try:
            data_connector = DataConnector()
            department_statuses = data_connector.load_department_data(tmp_path)
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"加载科室数据失败: {str(e)}")

        # 3. 执行差距分析
        gap_engine = GapEngine()
        clauses = standards_data.clauses if standards_data else []
        gap_results = gap_engine.analyze_batch(clauses, department_statuses)

        # 4. LLM深度分析（可选）
        llm_analyses = []
        if use_llm:
            llm_analyzer = GapLLMAnalyzer()
            non_compliant_gaps = [g for g in gap_results if not g.is_compliant()]
            for gap in non_compliant_gaps:
                llm_analysis = llm_analyzer.analyze_with_llm(gap)
                llm_analyses.append(llm_analysis)

        # 5. 生成报告
        report_gen = ReportGenerator(department=department)
        report_gen.add_gap_results(gap_results)
        report_gen.add_llm_analyses(llm_analyses)

        # 生成报告数据
        report_data = report_gen._build_report()
        report_dict = report_data.to_dict()

        # 生成报告ID并存储
        report_id = str(uuid.uuid4())[:8]
        _reports_store[report_id] = {
            "report": report_dict,
            "created_at": datetime.now().isoformat(),
            "department": department,
        }

        # 获取摘要
        summary = report_gen.get_report_summary()

        return {
            "report_id": report_id,
            "department": department,
            "summary": summary,
            "message": f"分析完成，发现 {summary['non_compliant']} 条差距，{summary['severe']} 条严重",
        }

    finally:
        # 清理临时文件
        import os
        try:
            os.unlink(tmp_path)
        except Exception:
            pass


@app.get("/reports/{report_id}", response_model=dict[str, Any], tags=["报告管理"])
async def get_report(report_id: str):
    """
    获取分析报告详情

    - **report_id**: 报告ID（在调用 POST /analyze 后获取）
    """
    if report_id not in _reports_store:
        raise HTTPException(status_code=404, detail=f"报告 '{report_id}' 不存在或已过期")

    report_info = _reports_store[report_id]
    report_data = report_info["report"]

    return {
        "report_id": report_id,
        "department": report_info["department"],
        "created_at": report_info["created_at"],
        "metadata": report_data["metadata"],
        "categorized_gaps": report_data["categorized_gaps"],
        "priority_fix_list": report_data["priority_fix_list"],
        "category_summary": report_data["category_summary"],
    }


@app.get("/reports", response_model=list[dict[str, Any]], tags=["报告管理"])
async def list_reports(
    limit: int = Query(10, ge=1, le=100, description="返回数量限制"),
):
    """
    获取报告列表（最近的分析记录）

    - **limit**: 返回数量限制（默认10条）
    """
    reports = []
    for report_id, info in _reports_store.items():
        report_data = info["report"]
        reports.append({
            "report_id": report_id,
            "department": info["department"],
            "created_at": info["created_at"],
            "metadata": report_data["metadata"],
        })

    # 按时间倒序
    reports.sort(key=lambda x: x["created_at"], reverse=True)

    return reports[:limit]


# ==================== 启动信息 ====================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)