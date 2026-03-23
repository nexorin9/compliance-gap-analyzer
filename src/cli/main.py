"""CLI客户端 - 基于click的CLI工具，支持条款管理和差距分析"""
import json
import sys
from datetime import datetime
from pathlib import Path

import click

# 添加项目根目录到路径，以便导入 analyzer 模块
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from src.analyzer.clause_parser import ClauseParser  # noqa: E402
from src.analyzer.data_connector import DataConnector, DataValidationError  # noqa: E402
from src.analyzer.gap_engine import GapEngine  # noqa: E402
from src.analyzer.gap_llm_analyzer import GapLLMAnalyzer  # noqa: E402
from src.analyzer.report_generator import ReportGenerator  # noqa: E402


# 默认数据路径
DEFAULT_STANDARDS_JSON = project_root / "data" / "standards" / "grade_评审条款.json"
DEFAULT_SAMPLES_CSV = project_root / "data" / "samples" / "科室现状示例.csv"
DEFAULT_OUTPUT_DIR = project_root / "output"


@click.group()
@click.version_option(version="1.0.0", prog_name="compliance-gap-analyzer")
def cli():
    """等级评审合规差距智能分析器

    输入等级评审条款和科室现状数据，AI自动比对输出结构化差距清单、
    修复建议和优先级排序。
    """
    pass


@cli.command()
@click.option(
    "--input",
    "-i",
    "input_csv",
    required=True,
    type=click.Path(exists=True),
    help="科室现状数据CSV文件路径",
)
@click.option(
    "--output",
    "-o",
    "output_dir",
    type=click.Path(),
    default=str(DEFAULT_OUTPUT_DIR),
    help="输出目录路径（默认: ./output）",
)
@click.option(
    "--standards",
    "-s",
    "standards_json",
    type=click.Path(exists=True),
    default=str(DEFAULT_STANDARDS_JSON),
    help="评审条款JSON文件路径",
)
@click.option(
    "--use-llm",
    is_flag=True,
    default=False,
    help="使用LLM进行深度差距分析（需要OPENAI_API_KEY环境变量）",
)
@click.option(
    "--department",
    "-d",
    "department_name",
    default="科室自评",
    help="科室名称（用于报告）",
)
def analyze(input_csv, output_dir, standards_json, use_llm, department_name):
    """分析科室现状与评审条款的差距

    示例：
        python -m src.cli.main analyze -i data/samples/科室现状示例.csv -o ./output
        python -m src.cli.main analyze -i data/samples/科室现状示例.csv --use-llm
    """
    click.echo("=" * 60)
    click.echo("等级评审合规差距分析")
    click.echo("=" * 60)

    # 确保输出目录存在
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    # 1. 加载评审条款
    click.echo("\n[1/5] 加载评审条款数据...")
    try:
        clause_parser = ClauseParser()
        standards_data = clause_parser.load_standards(standards_json)
        click.echo(f"      成功加载 {len(standards_data.clauses)} 条评审条款")
    except Exception as e:
        click.echo(f"      错误: 无法加载评审条款: {e}", err=True)
        sys.exit(1)

    # 2. 加载科室现状数据
    click.echo("\n[2/5] 加载科室现状数据...")
    try:
        data_connector = DataConnector()
        department_statuses = data_connector.load_department_data(input_csv)
        data_connector.validate_data()
        if data_connector.has_errors():
            errors = data_connector.get_validation_errors()
            click.echo(f"      警告: 发现 {len(errors)} 个数据验证问题")
            for err in errors[:5]:
                click.echo(f"        - {err}")
        click.echo(f"      成功加载 {len(department_statuses)} 条科室现状数据")
    except FileNotFoundError as e:
        click.echo(f"      错误: {e}", err=True)
        sys.exit(1)
    except DataValidationError as e:
        click.echo(f"      错误: 数据验证失败: {e}", err=True)
        sys.exit(1)

    # 3. 执行差距分析
    click.echo("\n[3/5] 执行差距分析...")
    gap_engine = GapEngine()
    clauses = standards_data.clauses
    gap_results = gap_engine.analyze_batch(clauses, department_statuses)
    gap_summary = gap_engine.get_gap_summary()
    click.echo(f"      总条款数: {gap_summary['total']}")
    click.echo(f"      达标数: {gap_summary['compliant']}")
    click.echo(f"      差距数: {gap_summary['non_compliant']}")
    click.echo(f"      达标率: {gap_summary['compliance_rate']}")

    # 4. LLM深度分析（可选）
    llm_analyses = []
    # 导入LLMGapAnalysis用于构建空分析
    from src.analyzer.gap_llm_analyzer import LLMGapAnalysis
    if use_llm:
        click.echo("\n[4/5] 执行LLM深度分析...")
        llm_analyzer = GapLLMAnalyzer()
        if llm_analyzer.is_mock_mode():
            click.echo("      注意: 未设置OPENAI_API_KEY，使用Mock模式")
        else:
            click.echo(f"      使用模型: {llm_analyzer.model}")

        # 只对差距项进行LLM分析
        non_compliant_gaps = [g for g in gap_results if not g.is_compliant()]
        for i, gap in enumerate(non_compliant_gaps, 1):
            click.echo(f"      分析进度: {i}/{len(non_compliant_gaps)}", nl=False)
            llm_analysis = llm_analyzer.analyze_with_llm(gap)
            llm_analyses.append(llm_analysis)
            click.echo("\r" + " " * 30 + "\r", nl=False)
        click.echo(f"      完成 {len(llm_analyses)} 项LLM分析")
    else:
        click.echo("\n[4/5] 跳过LLM深度分析（使用 --use-llm 启用）")
        # 即使不用LLM，也创建空分析以便生成报告
        for gap in gap_results:
            if not gap.is_compliant():
                llm_analyses.append(
                    LLMGapAnalysis(
                        original_gap=gap,
                        detailed_description=gap.gap_description,
                        repair_steps=[],
                        estimated_hours=0.0,
                        required_resources=[],
                        priority_score=0.0,
                    )
                )

    # 5. 生成报告
    click.echo("\n[5/5] 生成分析报告...")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_gen = ReportGenerator(department=department_name)
    report_gen.add_gap_results(gap_results)
    report_gen.add_llm_analyses(llm_analyses)

    # 生成三种格式的报告
    json_path = output_path / f"gap_report_{timestamp}.json"
    csv_path = output_path / f"gap_report_{timestamp}.csv"
    md_path = output_path / f"gap_report_{timestamp}.md"

    report_gen.generate_json(str(json_path))
    report_gen.generate_csv(str(csv_path))
    report_gen.generate_markdown(str(md_path))

    click.echo(f"      JSON报告: {json_path}")
    click.echo(f"      CSV报告: {csv_path}")
    click.echo(f"      Markdown报告: {md_path}")

    click.echo("\n" + "=" * 60)
    click.echo("分析完成！")
    click.echo("=" * 60)

    # 输出摘要
    summary = report_gen.get_report_summary()
    if summary["severe"] > 0:
        click.echo(f"\n严重警告: 有 {summary['severe']} 条严重差距需要优先处理！")
    if summary["moderate"] > 0:
        click.echo(f"提示: 有 {summary['moderate']} 条中等差距需要改进。")


@cli.command()
@click.option(
    "--input",
    "-i",
    "input_json",
    required=True,
    type=click.Path(exists=True),
    help="分析结果JSON文件路径",
)
@click.option(
    "--output",
    "-o",
    "output_path",
    type=click.Path(),
    help="输出文件路径（不指定则输出到stdout）",
)
@click.option(
    "--format",
    "-f",
    "output_format",
    type=click.Choice(["json", "csv", "markdown"], case_sensitive=False),
    default="markdown",
    help="输出格式（默认: markdown）",
)
def report(input_json, output_path, output_format):
    """从分析结果JSON生成不同格式的报告

    示例：
        python -m src.cli.main report -i output/gap_report_20240101_120000.json -f markdown
        python -m src.cli.main report -i output/gap_report_20240101_120000.json -f csv -o report.csv
    """
    click.echo("=" * 60)
    click.echo("报告生成工具")
    click.echo("=" * 60)

    # 加载分析结果
    click.echo(f"\n加载分析结果: {input_json}")
    try:
        with open(input_json, "r", encoding="utf-8") as f:
            report_data = json.load(f)
    except json.JSONDecodeError as e:
        click.echo(f"错误: JSON解析失败: {e}", err=True)
        sys.exit(1)
    except FileNotFoundError as e:
        click.echo(f"错误: 文件不存在: {e}", err=True)
        sys.exit(1)

    # 重建GapResult对象
    from src.analyzer.gap_engine import GapResult, Severity, LEVEL_PRIORITY

    gaps = []
    for item in report_data.get("categorized_gaps", []):
        # 将severity字符串转回枚举
        severity_str = item.get("severity", "中等")
        severity = Severity.NONE
        for s in Severity:
            if s.value == severity_str:
                severity = s
                break

        gap = GapResult(
            clause_id=item["clause_id"],
            clause_name=item["clause_name"],
            category=item["category"],
            required_level=item["required_level"],
            current_level=item["current_level"],
            level_gap=LEVEL_PRIORITY.get(item["required_level"], 3) - LEVEL_PRIORITY.get(item["current_level"], 0),
            severity=severity,
            gap_description=item["gap_description"],
            self_assessment="",
            check_points=[],
            keywords=[],
        )
        gaps.append(gap)

    # 重建LLMGapAnalysis
    llm_analyses = []
    if report_data.get("categorized_gaps"):
        from src.analyzer.gap_llm_analyzer import LLMGapAnalysis
        for item in report_data["categorized_gaps"]:
            # 找到对应的gap
            original_gap = None
            for g in gaps:
                if g.clause_id == item["clause_id"]:
                    original_gap = g
                    break
            if original_gap:
                llm_analysis = LLMGapAnalysis(
                    original_gap=original_gap,
                    detailed_description=item.get("detailed_description", ""),
                    repair_steps=item.get("repair_steps", []),
                    estimated_hours=item.get("estimated_hours", 0.0),
                    required_resources=item.get("required_resources", []),
                    priority_score=item.get("priority_score", 0.0),
                )
                llm_analyses.append(llm_analysis)

    # 生成报告
    department = report_data.get("metadata", {}).get("department", "未知科室")
    report_gen = ReportGenerator(department=department)
    report_gen.add_gap_results(gaps)
    report_gen.add_llm_analyses(llm_analyses)

    # 根据格式生成
    if output_format == "json":
        result = report_gen.generate_json(output_path) if output_path else report_gen.generate_json()
        output_content = result if not output_path else None
    elif output_format == "csv":
        result = report_gen.generate_csv(output_path) if output_path else report_gen.generate_csv()
        output_content = result if not output_path else None
    else:  # markdown
        result = report_gen.generate_markdown(output_path) if output_path else report_gen.generate_markdown()
        output_content = result if not output_path else None

    # 输出
    if output_content:
        click.echo("\n" + "=" * 60)
        click.echo(output_content)
    else:
        click.echo(f"\n报告已生成: {output_path}")

    click.echo("\n" + "=" * 60)
    click.echo("报告生成完成！")


@cli.command("list-standards")
@click.option(
    "--category",
    "-c",
    "category_id",
    type=str,
    help="按类别ID筛选（如: ylzl, hlgl, ygkz, yzgl）",
)
@click.option(
    "--level",
    "-l",
    "level",
    type=str,
    help="按要求等级筛选（A/B/C）",
)
@click.option(
    "--keyword",
    "-k",
    "keyword",
    type=str,
    help="按关键词搜索",
)
@click.option(
    "--standards",
    "-s",
    "standards_json",
    type=click.Path(exists=True),
    default=str(DEFAULT_STANDARDS_JSON),
    help="评审条款JSON文件路径",
)
@click.option(
    "--output",
    "-o",
    "output_path",
    type=click.Path(),
    help="输出到文件（可选）",
)
def list_standards(category_id, level, keyword, standards_json, output_path):
    """列出评审条款

    示例：
        python -m src.cli.main list-standards
        python -m src.cli.main list-standards --category ylzl
        python -m src.cli.main list-standards --level A
        python -m src.cli.main list-standards --keyword 医疗质量
    """
    # 加载条款数据
    try:
        clause_parser = ClauseParser()
        standards_data = clause_parser.load_standards(standards_json)
    except Exception as e:
        click.echo(f"错误: 无法加载评审条款: {e}", err=True)
        sys.exit(1)

    clauses = standards_data.clauses

    # 应用筛选
    if category_id:
        clauses = [c for c in clauses if c.category == category_id]

    if level:
        level = level.upper()
        clauses = [c for c in clauses if c.required_level == level]

    if keyword:
        clauses = clause_parser.search_clauses(keyword)

    # 输出结果
    output_lines = []
    output_lines.append("=" * 70)
    output_lines.append(f"等级评审条款列表（共 {len(clauses)} 条）")
    output_lines.append("=" * 70)

    if category_id:
        output_lines.append(f"类别筛选: {category_id}")
    if level:
        output_lines.append(f"等级筛选: {level}")
    if keyword:
        output_lines.append(f"关键词: {keyword}")

    output_lines.append("")

    # 按类别分组显示
    current_category = None
    categories = clause_parser.get_categories()
    category_map = {c.id: c.name for c in categories}

    for clause in clauses:
        if clause.category != current_category:
            current_category = clause.category
            cat_name = category_map.get(current_category, current_category)
            output_lines.append(f"\n【{cat_name}】({current_category})")
            output_lines.append("-" * 50)

        level_indicator = "✓" if clause.required_level == "A" else " " if clause.required_level == "B" else " "
        output_lines.append(
            f"  [{clause.id}] {clause.name} [要求等级:{clause.required_level}] {level_indicator}"
        )

    # 输出分类统计
    output_lines.append("\n" + "=" * 70)
    output_lines.append("分类统计:")
    category_stats = {}
    for c in clauses:
        cat = c.category
        if cat not in category_stats:
            category_stats[cat] = {"A": 0, "B": 0, "C": 0, "total": 0}
        category_stats[cat][c.required_level] += 1
        category_stats[cat]["total"] += 1

    for cat_id, stats in category_stats.items():
        cat_name = category_map.get(cat_id, cat_id)
        output_lines.append(f"  {cat_name}: A级{stats['A']}条, B级{stats['B']}条, C级{stats['C']}条 (共{stats['total']}条)")

    output_lines.append("=" * 70)

    output_text = "\n".join(output_lines)

    # 输出
    if output_path:
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(output_text)
        click.echo(f"条款列表已保存到: {output_path}")
    else:
        click.echo(output_text)


def main():
    """CLI入口函数"""
    cli()


if __name__ == "__main__":
    main()
