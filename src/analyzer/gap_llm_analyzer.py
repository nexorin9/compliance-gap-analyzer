"""LLM增强差距分析 - 调用LLM API对差距进行深度分析，生成更详细的差距描述和修复建议"""
import json
from dataclasses import dataclass, field
from typing import Optional

from .gap_engine import GapResult, Severity
from ..utils.config import get_openai_api_key, get_openai_api_base


@dataclass
class LLMGapAnalysis:
    """LLM增强分析结果"""
    original_gap: GapResult
    detailed_description: str = ""  # 差距详细描述
    repair_steps: list[str] = field(default_factory=list)  # 修复步骤（步骤化）
    estimated_hours: float = 0.0  # 预估工时（小时）
    required_resources: list[str] = field(default_factory=list)  # 所需资源
    priority_score: float = 0.0  # 优先级评分（1-10）

    def to_dict(self) -> dict:
        """转换为字典格式"""
        return {
            "clause_id": self.original_gap.clause_id,
            "clause_name": self.original_gap.clause_name,
            "category": self.original_gap.category,
            "required_level": self.original_gap.required_level,
            "current_level": self.original_gap.current_level,
            "severity": self.original_gap.severity.value,
            "detailed_description": self.detailed_description,
            "repair_steps": self.repair_steps,
            "estimated_hours": self.estimated_hours,
            "required_resources": self.required_resources,
            "priority_score": self.priority_score,
        }


# Few-shot prompt 模板
LLM_ANALYSIS_PROMPT = """你是医院等级评审合规差距分析专家。请分析以下差距并提供详细的修复建议。

## 条款信息
- 条款ID: {clause_id}
- 条款名称: {clause_name}
- 类别: {category}
- 要求等级: {required_level}
- 当前等级: {current_level}
- 检查要点: {check_points}
- 关键词: {keywords}

## 科室自评
{self_assessment}

## 原始差距分析
{gap_description}

## 输出要求
请以JSON格式输出，字段如下：
{{
    "detailed_description": "详细的差距描述（200-500字）",
    "repair_steps": ["步骤1", "步骤2", "步骤3"...],
    "estimated_hours": 预估工时（小时，数字）,
    "required_resources": ["资源1", "资源2"...],
    "priority_score": 优先级评分（1-10，10最高）
}}

请确保输出是有效的JSON格式，不要包含其他内容。

## 示例输出
{{
    "detailed_description": "该条款要求建立完善的医疗质量管理体系，目前科室仅有基本的质控制度，但缺乏系统性的质量指标监测和改进机制。主要问题包括：1）质量指标体系不完整；2）缺乏定期质量分析会议；3）改进措施执行不到位。",
    "repair_steps": [
        "1. 梳理现有质控制度，完善制度文本",
        "2. 建立关键质量指标体系（包含10项核心指标）",
        "3. 每月召开质量分析会议，形成会议纪要",
        "4. 制定改进计划并跟踪执行情况",
        "5. 整理佐证材料归档"
    ],
    "estimated_hours": 40,
    "required_resources": ["质控办人员支持", "信息系统支持", "相关科室配合"],
    "priority_score": 8
}}
"""


def _build_prompt(gap_result: GapResult, clause_check_points: list[str]) -> str:
    """构建分析prompt"""
    return LLM_ANALYSIS_PROMPT.format(
        clause_id=gap_result.clause_id,
        clause_name=gap_result.clause_name,
        category=gap_result.category,
        required_level=gap_result.required_level,
        current_level=gap_result.current_level,
        check_points="; ".join(clause_check_points) if clause_check_points else "无",
        keywords=", ".join(gap_result.keywords) if gap_result.keywords else "无",
        self_assessment=gap_result.self_assessment or "无自评说明",
        gap_description=gap_result.gap_description,
    )


def _parse_llm_response(response_text: str, original_gap: GapResult) -> LLMGapAnalysis:
    """解析LLM响应文本，提取结构化分析结果"""
    # 尝试提取JSON
    try:
        # 尝试直接解析
        data = json.loads(response_text)
    except json.JSONDecodeError:
        # 尝试提取JSON块
        import re
        json_match = re.search(r'\{[^{}]*"[^{}]*\}', response_text, re.DOTALL)
        if json_match:
            # 尝试更宽松的JSON匹配
            try:
                data = json.loads(json_match.group())
            except json.JSONDecodeError:
                # 尝试寻找 ```json ... ``` 块
                code_block_match = re.search(r'```json\s*(\{.*?\})\s*```', response_text, re.DOTALL)
                if code_block_match:
                    try:
                        data = json.loads(code_block_match.group(1))
                    except json.JSONDecodeError:
                        data = {}
                else:
                    data = {}
        else:
            data = {}

    # 提取各字段，提供默认值
    detailed_description = data.get("detailed_description", f"需要改进条款【{original_gap.clause_name}】，当前等级{original_gap.current_level}，要求等级{original_gap.required_level}。")

    repair_steps = data.get("repair_steps", [])
    if isinstance(repair_steps, str):
        repair_steps = [s.strip() for s in repair_steps.split("\n") if s.strip()]

    estimated_hours = data.get("estimated_hours", 0.0)
    if isinstance(estimated_hours, str):
        try:
            estimated_hours = float(estimated_hours)
        except ValueError:
            estimated_hours = 0.0

    required_resources = data.get("required_resources", [])
    if isinstance(required_resources, str):
        required_resources = [r.strip() for r in required_resources.split(",") if r.strip()]

    priority_score = data.get("priority_score", 5.0)
    if isinstance(priority_score, str):
        try:
            priority_score = float(priority_score)
        except ValueError:
            priority_score = 5.0

    # 根据严重程度调整优先级评分
    if original_gap.severity == Severity.SEVERE and priority_score < 7:
        priority_score = 7.0
    elif original_gap.severity == Severity.MODERATE and priority_score < 5:
        priority_score = 5.0

    return LLMGapAnalysis(
        original_gap=original_gap,
        detailed_description=detailed_description,
        repair_steps=repair_steps,
        estimated_hours=estimated_hours,
        required_resources=required_resources,
        priority_score=priority_score,
    )


class GapLLMAnalyzer:
    """LLM增强差距分析器 - 调用LLM API对差距进行深度分析"""

    def __init__(
        self,
        api_key: Optional[str] = None,
        api_base: Optional[str] = None,
        model: str = "gpt-3.5-turbo",
    ):
        """
        初始化LLM分析器

        Args:
            api_key: OpenAI API密钥（默认从环境变量OPENAI_API_KEY读取）
            api_base: API基础URL（默认从环境变量OPENAI_API_BASE读取）
            model: 模型名称，默认gpt-3.5-turbo
        """
        self.api_key = api_key or get_openai_api_key()
        self.api_base = api_base or get_openai_api_base()
        self.model = model
        self._mock_mode = not self.api_key

    def _call_openai_api(self, prompt: str) -> str:
        """
        调用OpenAI API

        Args:
            prompt: 输入提示

        Returns:
            API响应文本

        Raises:
            RuntimeError: API调用失败
        """
        if self._mock_mode:
            # Mock模式，返回示例响应
            return self._get_mock_response(prompt)

        try:
            import httpx

            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            }

            payload = {
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.3,
                "max_tokens": 2000,
            }

            # 处理API_BASE末尾的斜杠
            base_url = self.api_base.rstrip("/")

            with httpx.Client(timeout=60.0) as client:
                response = client.post(
                    f"{base_url}/chat/completions",
                    headers=headers,
                    json=payload,
                )

            if response.status_code != 200:
                raise RuntimeError(f"API调用失败: {response.status_code} - {response.text}")

            result = response.json()
            return result["choices"][0]["message"]["content"]

        except ImportError:
            raise RuntimeError("需要安装 httpx 库: pip install httpx")
        except Exception as e:
            raise RuntimeError(f"API调用失败: {e}")

    def _get_mock_response(self, prompt: str) -> str:
        """生成Mock响应（用于测试或无API密钥时）"""
        # 简单根据条款ID生成不同的mock响应
        if "医疗质量" in prompt:
            return json.dumps({
                "detailed_description": "该条款要求建立完善的医疗质量管理体系，目前科室在质量指标监测、改进机制执行等方面存在明显不足。主要问题包括：1）质量指标体系覆盖面不全；2）缺乏定期质量分析；3）PDCA改进循环未有效运行。",
                "repair_steps": [
                    "1. 完善医疗质量管理制度文本",
                    "2. 建立关键质量指标监测体系",
                    "3. 每月开展质量分析并形成报告",
                    "4. 制定改进计划并跟踪执行",
                    "5. 整理归档所有佐证材料"
                ],
                "estimated_hours": 48,
                "required_resources": ["质控办支持", "信息系统支持", "科室内部分工协作"],
                "priority_score": 8.5
            })
        elif "护理" in prompt:
            return json.dumps({
                "detailed_description": "护理管理条款要求建立科学的护理管理体系，目前科室在护理人员配置、培训考核等方面需要加强。",
                "repair_steps": [
                    "1. 完善护理管理制度",
                    "2. 加强护理人员培训",
                    "3. 建立护理质量考核机制",
                    "4. 规范护理文书记录"
                ],
                "estimated_hours": 32,
                "required_resources": ["护理部支持", "培训教材", "考核表单"],
                "priority_score": 7.0
            })
        elif "院感" in prompt or "感染" in prompt:
            return json.dumps({
                "detailed_description": "院感控制条款要求建立完善的感染防控体系，科室在院感监测、防控措施落实等方面需要持续改进。",
                "repair_steps": [
                    "1. 完善感染防控制度",
                    "2. 加强院感监测报告",
                    "3. 开展院感培训",
                    "4. 规范消毒隔离措施"
                ],
                "estimated_hours": 24,
                "required_resources": ["院感科支持", "防护物资", "监测设备"],
                "priority_score": 9.0
            })
        else:
            return json.dumps({
                "detailed_description": "该条款目前存在中等程度差距，需要从制度建设、人员培训、流程优化等方面进行改进。建议分阶段推进，先易后难。",
                "repair_steps": [
                    "1. 梳理现有制度流程",
                    "2. 识别关键改进点",
                    "3. 制定改进方案",
                    "4. 分步实施改进",
                    "5. 评估改进效果"
                ],
                "estimated_hours": 20,
                "required_resources": ["科室人员配合", "必要的资源支持"],
                "priority_score": 6.0
            })

    def analyze_with_llm(
        self,
        gap_result: GapResult,
        clause_check_points: Optional[list[str]] = None,
    ) -> LLMGapAnalysis:
        """
        使用LLM对差距进行深度分析

        Args:
            gap_result: 原始差距分析结果
            clause_check_points: 条款检查要点（可选）

        Returns:
            LLMGapAnalysis LLM增强分析结果
        """
        check_points = clause_check_points or gap_result.check_points
        prompt = _build_prompt(gap_result, check_points)

        try:
            response_text = self._call_openai_api(prompt)
            return _parse_llm_response(response_text, gap_result)
        except RuntimeError:
            # API调用失败时，返回基于规则的分析结果
            return self._fallback_analysis(gap_result)

    def _fallback_analysis(self, gap_result: GapResult) -> LLMGapAnalysis:
        """当LLM API不可用时，使用规则生成分析结果"""
        severity = gap_result.severity

        # 根据严重程度设置默认值
        if severity == Severity.SEVERE:
            priority = 8.0
            hours = 40.0
            resources = ["科室全员参与", "相关部门协调", "制度流程重构"]
        elif severity == Severity.MODERATE:
            priority = 6.0
            hours = 24.0
            resources = ["科室人员配合", "制度模板参考"]
        else:
            priority = 4.0
            hours = 12.0
            resources = ["科室人员配合"]

        steps = [
            f"1. 分析条款【{gap_result.clause_name}】的具体要求",
            f"2. 评估当前等级{gap_result.current_level}与要求等级{gap_result.required_level}的差距",
            "3. 制定针对性的改进计划",
            "4. 分步实施改进措施",
            "5. 整理完善佐证材料",
            "6. 进行内部自查达标"
        ]

        return LLMGapAnalysis(
            original_gap=gap_result,
            detailed_description=f"条款【{gap_result.clause_name}】差距为{gap_result.level_gap}个等级，属于{severity.value}程度差距。",
            repair_steps=steps,
            estimated_hours=hours,
            required_resources=resources,
            priority_score=priority,
        )

    def analyze_batch(
        self,
        gap_results: list[GapResult],
        clause_check_points_map: Optional[dict[str, list[str]]] = None,
    ) -> list[LLMGapAnalysis]:
        """
        批量使用LLM分析差距

        Args:
            gap_results: 原始差距分析结果列表
            clause_check_points_map: 条款ID到检查要点的映射

        Returns:
            LLMGapAnalysis列表
        """
        results = []
        for gap in gap_results:
            check_points = None
            if clause_check_points_map:
                check_points = clause_check_points_map.get(gap.clause_id)
            results.append(self.analyze_with_llm(gap, check_points))
        return results

    def is_mock_mode(self) -> bool:
        """检查是否处于Mock模式"""
        return self._mock_mode
