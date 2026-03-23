# 合规差距智能分析器 (Compliance Gap Analyzer)

## 项目简介

合规差距智能分析器是一款帮助医院科室精准准备等级评审材料的工具。通过输入等级评审条款和科室现状数据，AI 自动比对并输出结构化的差距清单、修复建议和优先级排序。

支持两种使用方式：
- **CLI 批量分析**：批量处理科室数据，快速生成差距报告
- **Web 单条款详情**：逐条查看条款要求和详细修复建议

## 功能特性

- 等级评审条款管理（医疗质量、护理管理、院感控制、医政管理四大类）
- 科室现状数据导入（CSV 格式）
- AI 驱动的差距分析与修复建议生成
- 多格式报告输出（JSON/CSV/Markdown）
- 优先级排序（基于严重程度和条款权重）
- RESTful API 接口
- 友好的 Web 界面

## 技术栈

- **Python 3.11+**
- FastAPI（API 服务）
- Click（CLI 工具）
- OpenAI API（LLM 增强分析）
- Pydantic（数据验证）

## 安装

```bash
# 克隆项目
git clone <repository-url>
cd compliance-gap-analyzer

# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或
.\venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt
```

## 配置

复制 `.env.example` 为 `.env` 并填入您的 OpenAI API 配置：

```bash
cp .env.example .env
```

编辑 `.env` 文件：
```
OPENAI_API_KEY=your_api_key_here
OPENAI_API_BASE=https://api.openai.com/v1
```

## 使用方法

### CLI 工具

```bash
# 分析科室数据
python -m src.cli.main analyze --input data/samples/科室现状示例.csv --output ./output

# 使用 LLM 增强分析
python -m src.cli.main analyze --input data/samples/科室现状示例.csv --output ./output --use-llm

# 查看条款列表
python -m src.cli.main list-standards --category 医疗质量

# 生成报告
python -m src.cli.main report --input output/gap_analysis.json --format markdown
```

### Web 界面

```bash
# 启动 API 服务
python -m uvicorn src.api.main:app --reload --port 8000

# 访问 http://localhost:8000 查看 Web 界面
```

## 项目结构

```
compliance-gap-analyzer/
├── src/
│   ├── analyzer/       # 核心分析引擎
│   ├── api/           # FastAPI 接口
│   ├── cli/           # CLI 工具
│   ├── web/           # Web 前端
│   └── utils/         # 工具函数
├── data/
│   ├── standards/      # 等级评审条款数据
│   └── samples/       # 示例科室数据
├── tests/             # 测试用例
├── buymeacoffee.png   # 打赏图片
└── README.md
```

## 等级评审条款分类

| 类别 | 说明 |
|------|------|
| 医疗质量 | 医疗质量管理与持续改进 |
| 护理管理 | 护理质量与安全管理 |
| 院感控制 | 医院感染管理 |
| 医政管理 | 医政管理与持续改进 |

## 报告示例

分析完成后，会生成包含以下内容的报告：
- 差距总览（差距数量、整体达成率）
- 分类差距清单（按严重程度排序）
- 优先修复清单（含具体修复步骤）

## License

MIT License

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
