"""
Agnes AI 公共配置模块。

从 .env 文件或环境变量读取 API 密钥，提供统一的配置常量。
"""

import os
import sys
from pathlib import Path


# ---- 尝试从 .env 加载（优先级：环境变量 > skill 根 .env > 项目 .env） ----
try:
    from dotenv import load_dotenv  # type: ignore[import-untyped]

    # Skill 根目录的 .env
    _skill_root = Path(__file__).resolve().parent.parent
    _skill_env = _skill_root / ".env"
    if _skill_env.exists():
        load_dotenv(_skill_env)

    # 项目根目录的 .env（会覆盖同名变量）
    _project_env = Path("E:/Projects/.env")
    if _project_env.exists():
        load_dotenv(_project_env, override=True)
except ImportError:
    pass

# ---- API 端点 ----
BASE_URL = "https://apihub.agnes-ai.com/v1"

# ---- 模型名称 ----
MODEL_VISION = "agnes-2.0-flash"          # 识图 / Vision
MODEL_IMAGE_GEN = "agnes-image-2.1-flash"  # 生图
MODEL_VIDEO_GEN = "agnes-video-v2.0"       # 生视频

# ---- 默认输出目录 ----
OUTPUT_DIR = Path("E:/Projects/output")


def get_api_key() -> str:
    """从环境变量读取 API key，缺失则报错退出。"""
    key = os.environ.get("AGNES_API_KEY")
    if not key:
        print("错误: 未设置 AGNES_API_KEY 环境变量")
        print("请设置环境变量或在 skill 根目录创建 .env 文件:")
        print("  echo AGNES_API_KEY=你的key > ~/.claude/skills/agnes-ai/.env")
        sys.exit(1)
    return key


def get_session():
    """返回一个绕过系统代理的 requests Session。"""
    import requests
    session = requests.Session()
    session.trust_env = False
    return session


def get_headers(api_key: str) -> dict[str, str]:
    """返回带认证的 HTTP 请求头。"""
    return {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }


def ensure_output_dir() -> Path:
    """确保输出目录存在并返回路径。"""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    return OUTPUT_DIR
