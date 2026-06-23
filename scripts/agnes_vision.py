"""
Agnes AI 识图脚本 —— 上传图片，获取 AI 对图片内容的理解描述。

用法:
    python agnes_vision.py --image cat.jpg
    python agnes_vision.py --image https://example.com/photo.png
    python agnes_vision.py --image cat.jpg --prompt "这张图片里有什么动物？"

依赖: pip install requests
"""

import argparse
import base64
import mimetypes
import sys
from pathlib import Path
from urllib.parse import urlparse

import requests

from agnes_config import BASE_URL, MODEL_VISION, get_api_key, get_headers, get_session


def is_url(path: str) -> bool:
    """判断字符串是否为 URL。"""
    parsed = urlparse(path)
    return parsed.scheme in ("http", "https")


def encode_image_base64(filepath: str) -> str:
    """将本地图片编码为 base64 data URL。"""
    mime_type, _ = mimetypes.guess_type(filepath)
    if mime_type is None:
        mime_type = "image/jpeg"
    with open(filepath, "rb") as f:
        data = base64.b64encode(f.read()).decode("utf-8")
    return f"data:{mime_type};base64,{data}"


def build_vision_payload(image_source: str, prompt: str) -> dict:
    """构建 OpenAI 兼容的 vision 请求体。"""
    if is_url(image_source):
        image_content = {"type": "image_url", "image_url": {"url": image_source}}
    else:
        image_content = {
            "type": "image_url",
            "image_url": {"url": encode_image_base64(image_source)},
        }

    return {
        "model": MODEL_VISION,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    image_content,
                ],
            }
        ],
        "max_tokens": 2048,
    }


def analyze_image(image_source: str, prompt: str) -> str:
    """发送图片到 Agnes Vision 模型并返回分析结果。"""
    payload = build_vision_payload(image_source, prompt)
    api_key = get_api_key()
    headers = get_headers(api_key)
    session = get_session()

    label = "URL" if is_url(image_source) else "本地文件"
    print(f"正在分析图片 ({label}) ...")
    resp = session.post(
        f"{BASE_URL}/chat/completions",
        headers=headers,
        json=payload,
        timeout=120,
    )
    resp.raise_for_status()
    result = resp.json()
    return result["choices"][0]["message"]["content"]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Agnes AI 识图 —— 上传图片让 AI 分析内容"
    )
    parser.add_argument(
        "--image", "-i", required=True,
        help="图片路径（本地文件或 HTTP URL）"
    )
    parser.add_argument(
        "--prompt", "-p",
        default="请详细描述这张图片的内容，包括主体、场景、颜色、构图和氛围。",
        help="自定义提问（默认：全面描述图片）"
    )
    args = parser.parse_args()

    if not is_url(args.image) and not Path(args.image).is_file():
        print(f"错误: 图片文件不存在: {args.image}")
        sys.exit(1)

    try:
        description = analyze_image(args.image, args.prompt)
        print("\n" + "=" * 60)
        # 安全打印，处理 GBK 终端无法显示的字符
        print(description.encode(sys.stdout.encoding or "utf-8", errors="replace").decode(sys.stdout.encoding or "utf-8", errors="replace"))
        print("=" * 60)
    except requests.exceptions.RequestException as e:
        print(f"请求失败: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
