"""配置管理 - 从 .env 文件加载环境变量"""
import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv


def find_env_file() -> Path:
    """查找项目根目录的 .env 文件"""
    # 从当前文件位置向上查找项目根目录
    current = Path(__file__).resolve()
    # src/utils/config.py -> 项目根目录
    project_root = current.parent.parent.parent
    env_file = project_root / ".env"
    return env_file


def load_config() -> None:
    """加载 .env 配置文件（仅加载一次）"""
    env_file = find_env_file()
    if env_file.exists():
        load_dotenv(env_file)
    else:
        # 尝试从当前工作目录加载
        load_dotenv()


def get_openai_api_key() -> str:
    """获取 OpenAI API 密钥"""
    return os.environ.get("OPENAI_API_KEY", "")


def get_openai_api_base() -> str:
    """获取 OpenAI API Base URL"""
    return os.environ.get("OPENAI_API_BASE", "https://api.openai.com/v1")


def get_config() -> dict[str, Optional[str]]:
    """获取完整配置字典"""
    return {
        "openai_api_key": get_openai_api_key(),
        "openai_api_base": get_openai_api_base(),
    }


# 在模块导入时自动加载配置
load_config()
