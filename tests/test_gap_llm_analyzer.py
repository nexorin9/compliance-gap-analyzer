"""gap_llm_analyzer 单元测试"""
import pytest
from unittest.mock import patch, MagicMock

from src.analyzer.gap_llm_analyzer import (
    GapLLMAnalyzer,
    LLMGapAnalysis,
    _build_prompt,
    _parse_llm_response,
)
from src.analyzer.gap_engine import GapResult, Severity
from src.analyzer.clause_parser import Clause


@pytest.fixture
def sample_gap_result():
    """创建示例差距结果"""
    return GapResult(
        clause_id="1.1.1",
        clause_name="医疗质量管理体系",
        category="医疗质量",
        required_level="A",
        current_level="C",
        level_gap=2,
        severity=Severity.SEVERE,
        gap_description="条款【医疗质量管理体系】严重不足。差距 2 个等级（要求：A，当前：C）。",
        self_assessment="科室已建立基本质控制度，但缺乏系统性质量指标监测。",
        check_points=["制度建设", "指标监测", "持续改进"],
        keywords=["质量", "管理", "体系"],
    )


@pytest.fixture
def sample_clause():
    """创建示例条款"""
    return Clause(
        id="1.1.1",
        category="医疗质量",
        name="医疗质量管理体系",
        required_level="A",
        keywords=["质量", "管理", "体系"],
        check_points=["制度建设", "指标监测", "持续改进"],
    )


class TestLLMGapAnalysis:
    """测试 LLMGapAnalysis 数据类"""

    def test_to_dict(self, sample_gap_result):
        """测试转换为字典"""
        analysis = LLMGapAnalysis(
            original_gap=sample_gap_result,
            detailed_description="详细描述",
            repair_steps=["步骤1", "步骤2"],
            estimated_hours=24.0,
            required_resources=["资源1"],
            priority_score=8.0,
        )

        result = analysis.to_dict()

        assert result["clause_id"] == "1.1.1"
        assert result["detailed_description"] == "详细描述"
        assert result["repair_steps"] == ["步骤1", "步骤2"]
        assert result["estimated_hours"] == 24.0
        assert result["priority_score"] == 8.0


class TestBuildPrompt:
    """测试 prompt 构建"""

    def test_build_prompt_with_check_points(self, sample_gap_result):
        """测试带检查要点的prompt构建"""
        check_points = ["制度建设", "指标监测", "持续改进"]
        prompt = _build_prompt(sample_gap_result, check_points)

        assert "1.1.1" in prompt
        assert "医疗质量管理体系" in prompt
        assert "制度建设" in prompt
        assert "A" in prompt
        assert "C" in prompt

    def test_build_prompt_empty_check_points(self, sample_gap_result):
        """测试空检查要点的prompt构建"""
        prompt = _build_prompt(sample_gap_result, [])

        assert "1.1.1" in prompt
        assert "医疗质量管理体系" in prompt
        assert "无" in prompt


class TestParseLLMResponse:
    """测试 LLM 响应解析"""

    def test_parse_valid_json(self, sample_gap_result):
        """测试解析有效JSON响应"""
        json_response = '''{
            "detailed_description": "详细描述文本",
            "repair_steps": ["步骤1", "步骤2", "步骤3"],
            "estimated_hours": 32.5,
            "required_resources": ["资源A", "资源B"],
            "priority_score": 7.5
        }'''

        result = _parse_llm_response(json_response, sample_gap_result)

        assert result.detailed_description == "详细描述文本"
        assert len(result.repair_steps) == 3
        assert result.estimated_hours == 32.5
        assert len(result.required_resources) == 2
        assert result.priority_score == 7.5

    def test_parse_json_with_estimated_hours_string(self, sample_gap_result):
        """测试解析字符串形式的预估工时"""
        json_response = '''{
            "detailed_description": "描述",
            "repair_steps": ["步骤1"],
            "estimated_hours": "40",
            "required_resources": [],
            "priority_score": 8.0
        }'''

        result = _parse_llm_response(json_response, sample_gap_result)

        assert result.estimated_hours == 40.0

    def test_parse_invalid_json_fallback(self, sample_gap_result):
        """测试无效JSON时的降级处理"""
        invalid_response = "这不是有效的JSON"

        result = _parse_llm_response(invalid_response, sample_gap_result)

        # 应该使用默认值
        assert result.detailed_description is not None
        assert "医疗质量管理体系" in result.detailed_description


class TestGapLLMAnalyzer:
    """测试 GapLLMAnalyzer 类"""

    def test_init_with_env_vars(self):
        """测试使用环境变量初始化"""
        with patch.dict("os.environ", {"OPENAI_API_KEY": "test-key"}):
            analyzer = GapLLMAnalyzer()
            assert analyzer.api_key == "test-key"
            assert not analyzer._mock_mode

    def test_init_without_api_key(self):
        """测试无API密钥时进入Mock模式"""
        with patch.dict("os.environ", {}, clear=True):
            analyzer = GapLLMAnalyzer()
            assert analyzer._mock_mode
            assert analyzer.is_mock_mode()

    def test_init_custom_api_base(self):
        """测试自定义API_BASE"""
        with patch.dict("os.environ", {"OPENAI_API_KEY": "test-key"}):
            analyzer = GapLLMAnalyzer(api_base="https://custom.api.com/v1")
            assert analyzer.api_base == "https://custom.api.com/v1"

    def test_fallback_analysis_severe(self, sample_gap_result):
        """测试降级分析（严重差距）"""
        analyzer = GapLLMAnalyzer()  # 无API密钥，进入mock模式

        result = analyzer._fallback_analysis(sample_gap_result)

        assert isinstance(result, LLMGapAnalysis)
        assert result.priority_score >= 7.0
        assert result.estimated_hours >= 40.0
        assert len(result.repair_steps) > 0

    def test_fallback_analysis_moderate(self, sample_gap_result):
        """测试降级分析（中等差距）"""
        sample_gap_result.severity = Severity.MODERATE
        sample_gap_result.level_gap = 1

        analyzer = GapLLMAnalyzer()

        result = analyzer._fallback_analysis(sample_gap_result)

        assert isinstance(result, LLMGapAnalysis)
        assert 5.0 <= result.priority_score < 7.0

    def test_analyze_with_llm_mock_mode(self, sample_gap_result):
        """测试Mock模式下的分析"""
        analyzer = GapLLMAnalyzer()  # 无API密钥

        result = analyzer.analyze_with_llm(sample_gap_result)

        assert isinstance(result, LLMGapAnalysis)
        assert result.detailed_description is not None
        assert len(result.repair_steps) > 0
        assert result.estimated_hours > 0
        assert result.priority_score > 0

    def test_analyze_batch_mock_mode(self, sample_gap_result):
        """测试批量分析（Mock模式）"""
        gap_results = [sample_gap_result] * 3
        analyzer = GapLLMAnalyzer()

        results = analyzer.analyze_batch(gap_results)

        assert len(results) == 3
        for result in results:
            assert isinstance(result, LLMGapAnalysis)

    def test_analyze_with_real_api(self, sample_gap_result):
        """测试真实API调用（使用httpx mock）"""
        # 设置环境变量
        with patch.dict("os.environ", {"OPENAI_API_KEY": "test-key"}):
            analyzer = GapLLMAnalyzer()

            # Mock httpx.Client
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "choices": [{
                    "message": {
                        "content": '{"detailed_description": "API分析结果", "repair_steps": ["步骤1"], "estimated_hours": 20, "required_resources": ["资源"], "priority_score": 7.0}'
                    }
                }]
            }

            with patch("httpx.Client") as mock_client_class:
                mock_client_instance = MagicMock()
                mock_client_instance.post.return_value = mock_response
                mock_client_class.return_value.__enter__.return_value = mock_client_instance

                result = analyzer.analyze_with_llm(sample_gap_result)

                assert isinstance(result, LLMGapAnalysis)
                assert result.detailed_description == "API分析结果"


class TestEndToEnd:
    """端到端测试"""

    def test_full_analysis_flow_mock(self, sample_gap_result):
        """完整的Mock分析流程"""
        # 1. 创建分析器
        analyzer = GapLLMAnalyzer()

        # 2. 执行分析
        result = analyzer.analyze_with_llm(sample_gap_result)

        # 3. 验证结果
        assert result.original_gap == sample_gap_result
        assert result.detailed_description
        assert len(result.repair_steps) >= 3
        assert result.estimated_hours > 0
        assert len(result.required_resources) >= 1
        assert 1.0 <= result.priority_score <= 10.0

        # 4. 转换为字典
        result_dict = result.to_dict()
        assert "clause_id" in result_dict
        assert "detailed_description" in result_dict
        assert "repair_steps" in result_dict

    def test_batch_analysis_multiple_gaps(self, sample_gap_result):
        """批量分析多个差距"""
        # 创建多个差距结果
        gap_results = []
        for i in range(5):
            gap = GapResult(
                clause_id=f"1.1.{i}",
                clause_name=f"条款{i}",
                category="医疗质量",
                required_level="A",
                current_level="C" if i % 2 == 0 else "B",
                level_gap=2 if i % 2 == 0 else 1,
                severity=Severity.SEVERE if i % 2 == 0 else Severity.MODERATE,
                gap_description=f"条款{i}差距描述",
                self_assessment="自评说明",
                check_points=["检查点"],
                keywords=["关键词"],
            )
            gap_results.append(gap)

        analyzer = GapLLMAnalyzer()
        results = analyzer.analyze_batch(gap_results)

        assert len(results) == 5
        for result in results:
            assert isinstance(result, LLMGapAnalysis)
            assert result.original_gap.clause_id.startswith("1.1.")
