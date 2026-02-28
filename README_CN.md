# LangChain 文档抓取器

[English](README.md)

一个 Python 脚本，自动从 [langchain-ai/docs](https://github.com/langchain-ai/docs) GitHub 仓库获取所有文档，将 MDX 文件转换为干净的 Markdown，并按主题合并输出。

## 为什么做这个？

LangChain 的文档分散在数百个 MDX 页面中。在浏览器里一篇一篇看既费时又低效，而且 MDX 格式无法直接用于大模型上下文、离线阅读或全文搜索。这个工具一键生成结构清晰的纯 Markdown 文件——可以直接喂给大模型、构建知识库，或者离线阅读。

## 特性

- **全自动** — 一条命令搞定，无需手动下载
- **零依赖** — 仅使用 Python 标准库 + Git，不需要 pip install 任何东西
- **MDX 转 Markdown** — 去除 JSX 组件、import 语句、frontmatter；提示框转为引用格式
- **按主题输出** — 生成 4 个合并的 Markdown 文件，每个都带目录索引
- **实时更新** — 每次运行都从 GitHub 拉取最新文档

## 输出文件

| 文件 | 内容 | 文章数 |
|------|------|--------|
| `langchain-python.md` | LangChain 核心文档 | ~51 篇 |
| `langgraph-python.md` | LangGraph 文档 | ~35 篇 |
| `deep-agents-python.md` | Deep Agents 文档 | ~18 篇 |
| `langsmith.md` | LangSmith 平台文档 | ~315 篇 |

每个文件包含：
- 文件头（生成时间、来源链接）
- 带锚点链接的编号目录
- 所有文章按 `---` 分隔，每篇带标题和源文件路径

## 环境要求

- **Python 3.10+**
- **Git**

仅此而已，不需要安装任何第三方包。

## 使用方法

```bash
git clone https://github.com/HighTricker/langchain-docs-fetcher.git
cd langchain-docs-fetcher
python fetch_docs.py
```

脚本会自动：
1. 浅克隆 `langchain-ai/docs` 仓库到临时目录
2. 扫描并处理 4 个目标目录下的所有 `.mdx` 文件
3. 在当前目录输出 4 个 Markdown 文件
4. 自动清理临时目录

## MDX 清洗规则

| MDX 语法 | 转换方式 |
|----------|----------|
| Frontmatter (`---...---`) | 提取 `title`，其余删除 |
| `import` 语句 | 删除 |
| `<Tip>`、`<Note>`、`<Warning>` | 转为 `> **Tip:** ...` 引用 |
| `:::note`、`:::tip` 等 | 转为引用格式 |
| `:::js` / `:::typescript` 块 | 删除（只保留 Python） |
| `:::python` 块 | 保留内容，去掉标记 |
| `<Accordion title="x">` | 转为 `<details><summary>` |
| `<Step title="x">` | 转为 `**Step: x**` |
| `<Tab title="x">` | 转为 `##### x` |
| `<CodeGroup>`、`<Tabs>` 等 | 删除标签，保留内容 |
| `<Icon>` | 删除 |
| JSX 组件（大写标签） | 删除 |
| HTML 注释 | 删除 |

## 许可证

MIT
