"""
Agnes AI 生图脚本 —— 输入文本描述，生成图片并下载到本地。

用法:
    python agnes_image.py --prompt "赛博朋克城市夜景"
    python agnes_image.py --prompt "..." --aspect 16:9 --quality 2K
    python agnes_image.py --prompt "..." --size 1024x1536 --output my_image.png

依赖: pip install requests
"""

import argparse
import sys
import time
from pathlib import Path

import requests

from agnes_config import BASE_URL, MODEL_IMAGE_GEN, get_api_key, get_headers, get_session, ensure_output_dir


# 宽高比 → size 计算（基于 quality 对应的 base 分辨率）
ASPECT_RATIOS = {
    "1:1":   (1, 1),
    "3:4":   (3, 4),
    "4:3":   (4, 3),
    "16:9":  (16, 9),
    "9:16":  (9, 16),
    "2:3":   (2, 3),
    "3:2":   (3, 2),
    "21:9":  (21, 9),
}

# quality → base 分辨率（短边像素）
QUALITY_BASE = {
    "1K": 512,
    "2K": 1024,
    "3K": 1536,
    "4K": 2048,
}

QUALITY_LEVELS = list(QUALITY_BASE.keys())


def aspect_to_size(aspect: str, quality: str) -> str:
    """将 aspect ratio + quality 转换为 API 的 size 参数（WxH）。"""
    base = QUALITY_BASE.get(quality, 1024)
    w_ratio, h_ratio = ASPECT_RATIOS[aspect]

    # 以短边为 base，等比例缩放
    if w_ratio >= h_ratio:
        # 横向或方形：高度为 base
        height = base
        width = int(base * w_ratio / h_ratio)
    else:
        # 纵向：宽度为 base
        width = base
        height = int(base * h_ratio / w_ratio)

    # 取整到 32 的倍数
    width = max(32, (width // 32) * 32)
    height = max(32, (height // 32) * 32)

    return f"{width}x{height}"


def generate_image(prompt: str, aspect: str, quality: str, n: int) -> list[str]:
    """调用 Agnes Image API 生成图片，返回图片 URL 列表。"""
    if aspect not in ASPECT_RATIOS:
        raise ValueError(f"无效宽高比: {aspect}，可选: {', '.join(ASPECT_RATIOS.keys())}")
    if quality not in QUALITY_LEVELS:
        raise ValueError(f"无效画质: {quality}，可选: {', '.join(QUALITY_LEVELS)}")

    size = aspect_to_size(aspect, quality)
    payload: dict[str, str | int] = {
        "model": MODEL_IMAGE_GEN,
        "prompt": prompt,
        "size": size,
        "n": n,
    }
    api_key = get_api_key()
    headers = get_headers(api_key)
    session = get_session()

    print(f"正在生成图片 (比例={aspect}, 尺寸={size}, 画质={quality}, 数量={n}) ...")
    resp = session.post(
        f"{BASE_URL}/images/generations",
        headers=headers,
        json=payload,
        timeout=300,
    )
    resp.raise_for_status()
    result = resp.json()

    urls: list[str] = []
    if "data" in result:
        for item in result["data"]:
            if "url" in item:
                urls.append(item["url"])
            elif "b64_json" in item:
                urls.append(item["b64_json"])
    elif "url" in result:
        urls.append(result["url"])
    elif "urls" in result:
        urls.extend(result["urls"])

    if not urls:
        print(f"响应内容: {result}")
        raise RuntimeError("未能从响应中提取图片 URL")

    return urls


def download_file(url: str, filepath: Path) -> None:
    """下载文件并保存到本地。"""
    session = get_session()
    resp = session.get(url, timeout=300)
    resp.raise_for_status()
    filepath.write_bytes(resp.content)
    print(f"已保存: {filepath}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Agnes AI 生图 —— 文本描述生成图片"
    )
    parser.add_argument("--prompt", "-p", required=True, help="图片描述文本")
    parser.add_argument(
        "--aspect", "-a", default="1:1", choices=list(ASPECT_RATIOS.keys()),
        help="宽高比（默认 1:1）"
    )
    parser.add_argument(
        "--quality", "-q", default="2K", choices=QUALITY_LEVELS,
        help="画质（默认 2K）"
    )
    parser.add_argument("--count", "-n", type=int, default=1, help="生成数量（1-4）")
    parser.add_argument("--output", "-o", help="输出文件名（不含后缀，自动加 .png）")
    args = parser.parse_args()

    if args.count < 1 or args.count > 4:
        print("错误: 生成数量需要在 1-4 之间")
        sys.exit(1)

    try:
        urls = generate_image(args.prompt, args.aspect, args.quality, args.count)
        print(f"生成成功，共 {len(urls)} 张图片")

        output_dir = ensure_output_dir()
        for i, url in enumerate(urls):
            if args.output and len(urls) == 1:
                name = args.output if args.output.endswith(".png") else args.output + ".png"
                filepath = output_dir / name
            else:
                timestamp = int(time.time())
                filepath = output_dir / f"agnes_image_{timestamp}_{i + 1}.png"
            download_file(url, filepath)

    except requests.exceptions.RequestException as e:
        print(f"请求失败: {e}")
        sys.exit(1)
    except ValueError as e:
        print(f"参数错误: {e}")
        sys.exit(1)
    except RuntimeError as e:
        print(f"生成失败: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
