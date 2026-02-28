"""
LangChain 文档批量下载与转换脚本

策略：先用 git 浅克隆仓库到临时目录，然后本地遍历 MDX 文件，
清洗为纯 Markdown，按主题合并输出。避免 API 速率限制。
"""

import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

# 修复 Windows 终端编码
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

# ── 配置 ──────────────────────────────────────────────────────────────

REPO = "langchain-ai/docs"
REPO_URL = f"https://github.com/{REPO}.git"
BRANCH = "main"

TOPICS = [
    {
        "name": "LangChain Python",
        "path": "src/oss/langchain",
        "output": "langchain-python.md",
    },
    {
        "name": "LangGraph Python",
        "path": "src/oss/langgraph",
        "output": "langgraph-python.md",
    },
    {
        "name": "Deep Agents Python",
        "path": "src/oss/deepagents",
        "output": "deep-agents-python.md",
    },
    {
        "name": "LangSmith",
        "path": "src/langsmith",
        "output": "langsmith.md",
    },
]

OUTPUT_DIR = Path(__file__).parent

# ── 克隆仓库 ──────────────────────────────────────────────────────────


def clone_repo(target_dir: str) -> Path:
    """浅克隆仓库到目标目录。"""
    print(f"正在浅克隆 {REPO} ...")
    cmd = [
        "git", "clone",
        "--depth", "1",
        "--branch", BRANCH,
        "--single-branch",
        "--filter=blob:none",
        REPO_URL,
        target_dir,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        # 如果 --filter 不支持，退回到普通浅克隆
        print("  带 filter 的克隆失败，退回到普通浅克隆...")
        cmd = [
            "git", "clone",
            "--depth", "1",
            "--branch", BRANCH,
            "--single-branch",
            REPO_URL,
            target_dir,
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if result.returncode != 0:
            print(f"克隆失败: {result.stderr}")
            raise RuntimeError("Git clone failed")

    print(f"  克隆完成: {target_dir}")
    return Path(target_dir)


def collect_mdx_files(base_dir: Path, sub_path: str) -> list[Path]:
    """收集目录下所有 .mdx 文件，排除 images/ 和 mermaid/ 目录。"""
    target = base_dir / sub_path
    if not target.exists():
        return []

    mdx_files = []
    for f in sorted(target.rglob("*.mdx")):
        # 排除 images 和 mermaid 目录下的文件
        parts = f.relative_to(target).parts
        if any(p in ("images", "mermaid") for p in parts):
            continue
        mdx_files.append(f)
    return mdx_files


# ── MDX 清洗 ──────────────────────────────────────────────────────────


def extract_frontmatter(content: str) -> tuple[str, str]:
    """提取 frontmatter 中的 title，返回 (title, 剩余内容)。"""
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", content, re.DOTALL)
    title = ""
    body = content
    if m:
        fm = m.group(1)
        body = content[m.end():]
        tm = re.search(r'^title:\s*["\']?(.+?)["\']?\s*$', fm, re.MULTILINE)
        if tm:
            title = tm.group(1).strip()
    return title, body


def clean_mdx(content: str) -> tuple[str, str]:
    """清洗 MDX 为纯 Markdown，返回 (title, cleaned_body)。"""
    title, body = extract_frontmatter(content)

    # 删除 import 语句
    body = re.sub(r"^import\s+.*$", "", body, flags=re.MULTILINE)

    # 转换提示框组件: <Tip>, <Note>, <Warning>, <Info>, <Caution>
    for tag, label in [
        ("Tip", "Tip"), ("Note", "Note"), ("Warning", "Warning"),
        ("Info", "Info"), ("Caution", "Caution"),
    ]:
        body = re.sub(
            rf"<{tag}(?:\s[^>]*)?>(.+?)</{tag}>",
            lambda m, l=label: _blockquote(l, m.group(1)),
            body, flags=re.DOTALL,
        )

    # 转换 :::note / :::tip 等 admonition 格式
    body = re.sub(
        r"^:::(note|tip|warning|info|caution)\s*\n(.*?)\n^:::$",
        lambda m: _blockquote(m.group(1).capitalize(), m.group(2)),
        body, flags=re.MULTILINE | re.DOTALL,
    )

    # 语言切换块：删除 js/javascript/typescript 块
    body = re.sub(
        r"^:::(js|javascript|typescript)\s*\n.*?\n^:::$",
        "", body, flags=re.MULTILINE | re.DOTALL,
    )
    # 去掉 :::python 标记但保留内容
    body = re.sub(r"^:::python\s*\n", "", body, flags=re.MULTILINE)

    # 转换 Accordion -> <details>
    body = re.sub(
        r'<Accordion\s+title="([^"]*)"[^>]*>(.*?)</Accordion>',
        r"<details>\n<summary>\1</summary>\n\n\2\n</details>",
        body, flags=re.DOTALL,
    )

    # 转换 <Step title="xxx">
    body = re.sub(r'<Step\s+title="([^"]*)"[^>]*/?>', r"\n**Step: \1**\n", body)
    body = re.sub(r"</Step>", "", body)

    # 转换 <Tab title="xxx">
    body = re.sub(r'<Tab\s+title="([^"]*)"[^>]*/?>', r"\n##### \1\n", body)
    body = re.sub(r"</Tab>", "", body)

    # 删除包装标签，保留内容
    for tag in ["CodeGroup", "Steps", "Tabs", "Expandable", "CodeTabs",
                "TabItem", "Card", "CardGroup", "ResponseField",
                "ParamField", "Frame", "Snippet"]:
        body = re.sub(rf"</?{tag}(?:\s[^>]*)?>", "", body)

    # 删除 <Icon> 组件
    body = re.sub(r"<Icon\s[^>]*/>", "", body)
    body = re.sub(r"<Icon\s[^>]*>.*?</Icon>", "", body, flags=re.DOTALL)

    # 删除 HTML 注释
    body = re.sub(r"<!--.*?-->", "", body, flags=re.DOTALL)

    # 删除剩余的自闭合 JSX 标签
    body = re.sub(r"<[A-Z]\w*\s[^>]*/>\s*", "", body)

    # 删除剩余的 JSX 开闭标签（大写开头 = React 组件）
    body = re.sub(r"</?[A-Z]\w*(?:\s[^>]*)?>", "", body)

    # 清理独立的 ::: 标记
    body = re.sub(r"^:::$", "", body, flags=re.MULTILINE)

    # 压缩连续空行
    body = re.sub(r"\n{3,}", "\n\n", body)

    body = body.strip()
    return title, body


def _blockquote(label: str, content: str) -> str:
    """将内容转换为 blockquote 格式。"""
    lines = content.strip().split("\n")
    quoted = "\n".join(f"> {line}" for line in lines)
    return f"> **{label}:**\n{quoted}"


# ── 标题锚点 ─────────────────────────────────────────────────────────


def make_anchor(title: str) -> str:
    """将标题转换为 Markdown 锚点。"""
    anchor = title.lower()
    anchor = re.sub(r"[^\w\s-]", "", anchor)
    anchor = re.sub(r"\s+", "-", anchor.strip())
    return anchor


# ── 主流程 ────────────────────────────────────────────────────────────


def process_topic(repo_dir: Path, topic: dict):
    """处理单个主题：收集文件 -> 清洗 -> 合并输出。"""
    name = topic["name"]
    sub_path = topic["path"]
    output_file = OUTPUT_DIR / topic["output"]

    print(f"\n{'='*60}")
    print(f"  处理: {name}")
    print(f"  路径: {sub_path}")
    print(f"{'='*60}")

    # 1. 收集文件
    mdx_files = collect_mdx_files(repo_dir, sub_path)
    print(f"  找到 {len(mdx_files)} 个 .mdx 文件")

    if not mdx_files:
        print("  [!] 未找到任何文件，跳过")
        return

    # 2. 读取并清洗
    articles = []
    for i, fpath in enumerate(mdx_files, 1):
        rel = fpath.relative_to(repo_dir / sub_path)
        print(f"  [{i}/{len(mdx_files)}] {rel}", end="", flush=True)

        try:
            raw = fpath.read_text(encoding="utf-8")
            title, body = clean_mdx(raw)

            if not title:
                title = fpath.stem.replace("-", " ").replace("_", " ").title()

            if body:
                # 使用相对于 sub_path 的路径作为 source
                source = f"{sub_path}/{rel}".replace("\\", "/")
                articles.append({
                    "title": title,
                    "source": source,
                    "body": body,
                })
                print(" - OK")
            else:
                print(" - [跳过:空]")
        except Exception as e:
            print(f" - [失败: {e}]")

    print(f"  成功处理 {len(articles)} 篇文章")

    if not articles:
        print("  [!] 无有效文章，跳过输出")
        return

    # 3. 生成合并文档
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    source_url = f"https://github.com/{REPO}/tree/{BRANCH}/{sub_path}"

    lines = []
    lines.append(f"# {name} 文档合集\n")
    lines.append(f"> 生成时间: {now} | 来源: [{REPO}]({source_url}) | 文件数量: {len(articles)}\n")

    # 目录
    lines.append("## 目录\n")
    seen_anchors: dict[str, int] = {}
    anchors: list[str] = []
    for idx, article in enumerate(articles, 1):
        anchor = make_anchor(article["title"])
        if anchor in seen_anchors:
            seen_anchors[anchor] += 1
            anchor = f"{anchor}-{seen_anchors[anchor]}"
        else:
            seen_anchors[anchor] = 0
        anchors.append(anchor)
        lines.append(f"{idx}. [{article['title']}](#{anchor})")

    lines.append("")
    lines.append("---\n")

    # 文章内容
    for article, anchor in zip(articles, anchors):
        lines.append(f"# {article['title']}\n")
        lines.append(f"> 源文件: `{article['source']}`\n")
        lines.append(article["body"])
        lines.append("\n\n---\n")

    output_file.write_text("\n".join(lines), encoding="utf-8")
    size_kb = output_file.stat().st_size / 1024
    print(f"  [OK] 已写入: {output_file.name} ({size_kb:.1f} KB)")


def main():
    print("LangChain 文档批量下载与转换")
    print(f"仓库: {REPO} (分支: {BRANCH})")
    print(f"输出目录: {OUTPUT_DIR}\n")

    # 创建临时目录用于克隆
    tmp_dir = tempfile.mkdtemp(prefix="langchain_docs_")

    try:
        # 克隆仓库
        repo_dir = clone_repo(tmp_dir)

        # 处理每个主题
        for topic in TOPICS:
            process_topic(repo_dir, topic)

        print("\n" + "=" * 60)
        print("  全部完成!")
        print("=" * 60)

        # 汇总
        print("\n生成文件:")
        for topic in TOPICS:
            f = OUTPUT_DIR / topic["output"]
            if f.exists():
                size = f.stat().st_size / 1024
                print(f"  {topic['output']:30s} {size:8.1f} KB")
            else:
                print(f"  {topic['output']:30s}   [未生成]")

    finally:
        # 清理临时目录
        print(f"\n清理临时目录: {tmp_dir}")
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
