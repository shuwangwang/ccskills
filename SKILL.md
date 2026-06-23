---
name: agnes-ai
description: >
  Agnes AI 多模态工具 —— 识图（vision）、生图（image generation）、生视频（video generation）。
  当用户提到"生成图片"、"生成图像"、"AI生图"、"识图"、"图片识别"、"分析这张图"、"生成视频"、
  "AI视频"、"文生视频"、"图生视频"、或任何图片/视频生成与分析需求时，使用此技能。
  也适用于用户说"Agnes"、"用Agnes"等场景。
---

# Agnes AI 多模态技能

## 核心规则

**收到生图需求后，直接执行 Bash 命令生成图片，不需要问用户任何确认。**
**收到识图需求后，直接执行 Bash 命令分析图片，不需要问用户任何确认。**
**收到生视频需求后，直接执行 Bash 命令生成视频，不需要问用户任何确认。**

用户说"生成一张...的图片" → 立刻运行 `python scripts/agnes_image.py --prompt "..."`。
用户说"分析这张图" → 立刻运行 `python scripts/agnes_vision.py --image ...`。
用户说"生成一个...的视频" → 立刻运行 `python scripts/agnes_video.py --prompt "..."`。

## 前置条件

- API key 已配置在 `~/.claude/skills/agnes-ai/.env`，脚本自动加载
- `requests` 和 `python-dotenv` 已安装

## 脚本用法

工作目录：`C:\Users\48291\.claude\skills\agnes-ai`
默认输出：`E:/Projects/output/`

### 1. 生图 — `python scripts/agnes_image.py`

```bash
python scripts/agnes_image.py --prompt "prompt" --aspect 9:16 --quality 2K --output filename
```

参数：
- `--prompt` / `-p`（必填）：英文更佳，精炼描述最重要元素
- `--aspect` / `-a`：`1:1` `3:4` `4:3` `16:9` `9:16` `2:3` `3:2` `21:9`（默认 `1:1`）
- `--quality` / `-q`：`1K` `2K` `3K` `4K`（默认 `2K`）
- `--output` / `-o`：文件名（自动加 .png 后缀）

### 2. 识图 — `python scripts/agnes_vision.py`

```bash
python scripts/agnes_vision.py --image <图片路径或URL>
python scripts/agnes_vision.py --image cat.jpg --prompt "描述这个图片"
```

### 3. 生视频 — `python scripts/agnes_video.py`

```bash
python scripts/agnes_video.py --prompt "描述" --fps 24 --duration 5
```

## API 模型

| 用途 | 模型 |
|------|------|
| 识图 | `agnes-2.0-flash` |
| 生图 | `agnes-image-2.1-flash` |
| 生视频 | `agnes-video-v2.0` |

Base URL: `https://apihub.agnes-ai.com/v1`

## 配置

- API key：`AGNES_API_KEY=sk-...` 在 `.env`
- 输出路径：`E:/Projects/output/`
