# Compliance Gap Analyzer

## Project Overview

The Compliance Gap Analyzer is a tool that helps hospital departments accurately prepare materials for hospital grading reviews. By inputting grading review criteria and department current status data, AI automatically compares and outputs structured gap lists, remediation suggestions, and priority rankings.

It supports two usage modes:
- **CLI Batch Analysis**: Batch process department data and quickly generate gap reports
- **Web Single-Criteria Details**: View criteria requirements and detailed remediation suggestions item by item

## Features

- Grading review criteria management (four categories: Medical Quality, Nursing Management, Infection Control, Medical Administration)
- Department current status data import (CSV format)
- AI-driven gap analysis and remediation suggestion generation
- Multi-format report output (JSON/CSV/Markdown)
- Priority ranking (based on severity and criteria weight)
- RESTful API interface
- User-friendly Web interface

## Tech Stack

- **Python 3.11+**
- FastAPI (API service)
- Click (CLI tool)
- OpenAI API (LLM enhanced analysis)
- Pydantic (Data validation)

## Installation

```bash
# Clone the project
git clone <repository-url>
cd compliance-gap-analyzer

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or
.\venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt
```

## Configuration

Copy `.env.example` to `.env` and fill in your OpenAI API configuration:

```bash
cp .env.example .env
```

Edit the `.env` file:
```
OPENAI_API_KEY=your_api_key_here
OPENAI_API_BASE=https://api.openai.com/v1
```

## Usage

### CLI Tool

```bash
# Analyze department data
python -m src.cli.main analyze --input data/samples/科室现状示例.csv --output ./output

# Use LLM enhanced analysis
python -m src.cli.main analyze --input data/samples/科室现状示例.csv --output ./output --use-llm

# View criteria list
python -m src.cli.main list-standards --category 医疗质量

# Generate report
python -m src.cli.main report --input output/gap_analysis.json --format markdown
```

### Web Interface

```bash
# Start API server
python -m uvicorn src.api.main:app --reload --port 8000

# Visit http://localhost:8000 to view the Web interface
```

## Project Structure

```
compliance-gap-analyzer/
├── src/
│   ├── analyzer/       # Core analysis engine
│   ├── api/           # FastAPI interface
│   ├── cli/           # CLI tool
│   ├── web/           # Web frontend
│   └── utils/         # Utility functions
├── data/
│   ├── standards/      # Grading review criteria data
│   └── samples/       # Sample department data
├── tests/             # Test cases
├── buymeacoffee.png   # Donation image
└── README.md
```

## Grading Review Criteria Categories

| Category | Description |
|----------|-------------|
| Medical Quality | Medical quality management and continuous improvement |
| Nursing Management | Nursing quality and safety management |
| Infection Control | Hospital infection management |
| Medical Administration | Medical administration and continuous improvement |

## Report Example

After analysis, a report containing the following will be generated:
- Gap overview (number of gaps, overall achievement rate)
- Categorized gap list (sorted by severity)
- Priority remediation list (with specific remediation steps)

## License

MIT License
