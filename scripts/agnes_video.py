"""
Agnes AI 生视频脚本 —— 文本描述或图片生成视频（异步任务模式）。

用法:
    python agnes_video.py --prompt "一只猫在海滩上散步"
    python agnes_video.py --prompt "..." --image start.jpg --fps 24 --duration 5
    python agnes_video.py --prompt "..." --quality 2K --output my_video.mp4
    python agnes_video.py --prompt "..." --verbose

依赖: pip install requests
"""

import argparse
import base64
import mimetypes
import sys
import time
from pathlib import Path

import requests

from agnes_config import BASE_URL, MODEL_VIDEO_GEN, get_api_key, get_headers, get_session, ensure_output_dir


QUALITY_LEVELS = ["1K", "2K"]

# API 可能返回的视频 URL 字段名（按优先级排列）
VIDEO_URL_FIELDS = [
    "video_url",
    "url",
    "output_url",
    "remixed_from_video_id",
    "download_url",
    "result_url",
    "cdn_url",
]

# 任务完成的终端状态
COMPLETED_STATUSES = {"completed", "succeeded", "done"}
FAILED_STATUSES = {"failed", "error", "cancelled"}

# 超时 & 重试配置
REQ_TIMEOUT_POST = 120
REQ_TIMEOUT_POLL = 60
REQ_TIMEOUT_DL = 600
DOWNLOAD_MAX_RETRIES = 3
DOWNLOAD_RETRY_DELAY = 5
POLL_MAX_WAIT = 1800
POLL_INTERVAL_DEFAULT = 10


def extract_video_url(result: dict, verbose: bool = False) -> str | None:
    """从 API 响应中提取视频下载 URL。

    按 VIDEO_URL_FIELDS 优先级遍历字段；若仍未找到，尝试在响应中搜索
    以 http 开头且包含 video_id 的字符串值。
    """
    for field in VIDEO_URL_FIELDS:
        value = result.get(field)
        if value and isinstance(value, str) and value.startswith("http"):
            if verbose:
                print(f"  [verbose] URL 来源字段: {field}")
            return value

    # 兜底：遍历所有字段查找 http URL
    video_id = result.get("video_id")
    for key, val in result.items():
        if isinstance(val, str) and val.startswith("http"):
            if video_id is None or video_id in val:
                if verbose:
                    print(f"  [verbose] URL 来源字段(兜底): {key}")
                return val

    return None


def create_video_task(
    prompt: str,
    image_path: str | None,
    quality: str,
    num_frames: int,
    frame_rate: int,
    verbose: bool = False,
) -> str:
    """创建视频生成任务，返回 task_id。"""
    if quality not in QUALITY_LEVELS:
        raise ValueError(f"无效画质: {quality}，可选: {', '.join(QUALITY_LEVELS)}")

    payload: dict[str, str | int] = {
        "model": MODEL_VIDEO_GEN,
        "prompt": prompt,
        "quality": quality,
        "num_frames": num_frames,
        "frame_rate": frame_rate,
    }

    if image_path:
        mime_type, _ = mimetypes.guess_type(image_path)
        if mime_type is None:
            mime_type = "image/jpeg"
        with open(image_path, "rb") as f:
            img_data = base64.b64encode(f.read()).decode("utf-8")
        payload["image"] = f"data:{mime_type};base64,{img_data}"

    headers = get_headers(get_api_key())
    session = get_session()
    mode = "图生视频" if image_path else "文生视频"
    print(f"正在创建{mode}任务 ...")

    resp = session.post(
        f"{BASE_URL}/videos",
        headers=headers,
        json=payload,
        timeout=REQ_TIMEOUT_POST,
    )
    resp.raise_for_status()
    result = resp.json()

    if verbose:
        import json
        print(f"  [verbose] 创建响应: {json.dumps(result, ensure_ascii=False, indent=2)}")

    task_id = result.get("id") or result.get("task_id")
    if not task_id:
        print(f"响应内容: {result}")
        raise RuntimeError("未能从响应中获取任务 ID")
    print(f"任务已创建: {task_id}")
    return task_id


def poll_task(task_id: str, poll_interval: int = POLL_INTERVAL_DEFAULT, verbose: bool = False) -> str:
    """轮询任务状态直到完成，返回视频 URL。"""
    headers = get_headers(get_api_key())
    session = get_session()
    start_time = time.time()

    while True:
        elapsed = int(time.time() - start_time)
        if elapsed > POLL_MAX_WAIT:
            raise TimeoutError(
                f"任务超时（已等待 {POLL_MAX_WAIT}s / {POLL_MAX_WAIT // 60}min），"
                f"任务 ID: {task_id}"
            )

        resp = session.get(
            f"{BASE_URL}/videos/{task_id}",
            headers=headers,
            timeout=REQ_TIMEOUT_POLL,
        )
        resp.raise_for_status()
        result = resp.json()

        status = result.get("status", "").lower()
        progress = result.get("progress", "?")

        if verbose:
            import json
            print(f"  [verbose] 轮询响应: {json.dumps(result, ensure_ascii=False, indent=2)}")

        # 完成态
        if status in COMPLETED_STATUSES:
            video_url = extract_video_url(result, verbose=verbose)
            if not video_url:
                print(f"任务标记为完成但未找到视频 URL，完整响应: {result}")
                raise RuntimeError(f"任务完成但无视频 URL，响应字段: {list(result.keys())}")
            return video_url

        # 失败态
        if status in FAILED_STATUSES:
            error_msg = result.get("error") or result.get("message") or "未知错误"
            raise RuntimeError(f"任务失败: {error_msg}")

        # 进行中
        mins = elapsed // 60
        secs = elapsed % 60
        print(
            f"  状态: {status} ({progress}%) — "
            f"已等待 {mins}m{secs}s，{poll_interval}s 后重试..."
        )
        time.sleep(poll_interval)


def download_file(url: str, filepath: Path, verbose: bool = False) -> None:
    """下载视频文件到本地，支持自动重试。"""
    session = get_session()
    last_error: Exception | None = None

    for attempt in range(DOWNLOAD_MAX_RETRIES):
        try:
            if verbose:
                print(f"  [verbose] 下载尝试 {attempt + 1}/{DOWNLOAD_MAX_RETRIES}: {url}")
            resp = session.get(url, timeout=REQ_TIMEOUT_DL)
            resp.raise_for_status()
            filepath.write_bytes(resp.content)
            size_mb = len(resp.content) / 1024 / 1024
            print(f"已保存: {filepath} ({size_mb:.1f} MB)")
            return
        except requests.exceptions.RequestException as e:
            last_error = e
            if attempt < DOWNLOAD_MAX_RETRIES - 1:
                print(f"  下载重试 {attempt + 1}/{DOWNLOAD_MAX_RETRIES}: {e}")
                time.sleep(DOWNLOAD_RETRY_DELAY)

    raise RuntimeError(f"下载失败（已重试 {DOWNLOAD_MAX_RETRIES} 次）: {last_error}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Agnes AI 生视频 —— 文本或图片生成视频"
    )
    parser.add_argument("--prompt", "-p", required=True, help="视频描述文本")
    parser.add_argument("--image", "-i", help="起始图片路径（图生视频模式）")
    parser.add_argument(
        "--quality", "-q", default="2K", choices=QUALITY_LEVELS,
        help="画质（默认 2K）"
    )
    parser.add_argument(
        "--fps", type=int, default=24,
        help="帧率 8-60（默认 24）"
    )
    parser.add_argument(
        "--duration", "-d", type=int, default=5,
        help="视频时长（秒），自动换算帧数（默认 5s）"
    )
    parser.add_argument("--output", "-o", help="输出文件名")
    parser.add_argument(
        "--poll", type=int, default=POLL_INTERVAL_DEFAULT,
        help=f"轮询间隔秒数（默认 {POLL_INTERVAL_DEFAULT}s）"
    )
    parser.add_argument(
        "--verbose", "-v", action="store_true",
        help="显示详细调试信息（API 请求/响应等）"
    )
    args = parser.parse_args()

    if args.image and not Path(args.image).is_file():
        print(f"错误: 图片文件不存在: {args.image}")
        sys.exit(1)

    # 帧数计算：API 要求帧数为 8 的倍数 + 1（如 9, 17, 25, ..., 441）
    raw_frames = args.duration * args.fps
    num_frames = (raw_frames // 8) * 8 + 1
    num_frames = max(9, min(441, num_frames))
    actual_duration = num_frames / args.fps

    if args.verbose:
        print(
            f"视频参数: {num_frames} 帧 @ {args.fps}fps "
            f"≈ {actual_duration:.2f}s（原始: {args.duration}s, raw={raw_frames}）"
        )
    else:
        print(f"视频参数: {num_frames} 帧 @ {args.fps}fps ≈ {actual_duration:.1f}s")

    try:
        task_id = create_video_task(
            prompt=args.prompt,
            image_path=args.image,
            quality=args.quality,
            num_frames=num_frames,
            frame_rate=args.fps,
            verbose=args.verbose,
        )

        print("等待视频生成（异步任务，可能需要数分钟）...")
        video_url = poll_task(task_id, poll_interval=args.poll, verbose=args.verbose)

        print("视频生成完成，正在下载...")
        output_dir = ensure_output_dir()
        filename = args.output or f"agnes_video_{task_id}.mp4"
        filepath = output_dir / filename

        download_file(video_url, filepath, verbose=args.verbose)

    except requests.exceptions.RequestException as e:
        print(f"请求失败: {e}")
        sys.exit(1)
    except (ValueError, RuntimeError, TimeoutError) as e:
        print(f"生成失败: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
