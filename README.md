# LangChain Docs Fetcher

[中文版](README_CN.md)

A Python script that automatically fetches all documentation from the [langchain-ai/docs](https://github.com/langchain-ai/docs) GitHub repository, converts MDX files into clean Markdown, and merges them into topic-based collections.

## Why?

LangChain's documentation is spread across hundreds of MDX pages. Reading them one by one in a browser is time-consuming, and the MDX format isn't directly usable for LLM context, offline reading, or full-text search. This tool solves that by producing clean, well-structured Markdown files — ready for feeding into LLMs, building knowledge bases, or simply reading offline.

## Features

- **Fully automatic** — one command, no manual downloading needed
- **No third-party dependencies** — uses only Python standard library + Git
- **MDX-to-Markdown conversion** — strips JSX components, imports, frontmatter; converts admonitions to blockquotes
- **Topic-based output** — generates 4 merged Markdown files with table of contents
- **Always up-to-date** — fetches the latest docs from GitHub on every run

## Output Files

| File | Content | Articles |
|------|---------|----------|
| `langchain-python.md` | LangChain core docs | ~51 |
| `langgraph-python.md` | LangGraph docs | ~35 |
| `deep-agents-python.md` | Deep Agents docs | ~18 |
| `langsmith.md` | LangSmith platform docs | ~315 |

Each file contains:
- A header with generation timestamp and source link
- A numbered table of contents with anchor links
- All articles separated by `---`, each with its title and source file path

## Prerequisites

- **Python 3.10+**
- **Git**

That's it. No `pip install` needed.

## Usage

```bash
git clone https://github.com/HighTricker/langchain-docs-fetcher.git
cd langchain-docs-fetcher
python fetch_docs.py
```

The script will:
1. Shallow-clone the `langchain-ai/docs` repo to a temp directory
2. Scan and process all `.mdx` files in the 4 target directories
3. Output 4 Markdown files to the current directory
4. Automatically clean up the temp directory

## MDX Cleaning Rules

| MDX Syntax | Conversion |
|------------|------------|
| Frontmatter (`---...---`) | Extracted `title`, rest removed |
| `import` statements | Removed |
| `<Tip>`, `<Note>`, `<Warning>` | `> **Tip:** ...` blockquote |
| `:::note`, `:::tip`, etc. | Blockquote format |
| `:::js` / `:::typescript` blocks | Removed (Python-only) |
| `:::python` blocks | Keep content, remove markers |
| `<Accordion title="x">` | `<details><summary>` |
| `<Step title="x">` | `**Step: x**` |
| `<Tab title="x">` | `##### x` |
| `<CodeGroup>`, `<Tabs>`, etc. | Removed (content preserved) |
| `<Icon>` | Removed |
| JSX components (uppercase tags) | Removed |
| HTML comments | Removed |

## License

MIT
