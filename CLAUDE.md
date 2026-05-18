# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

auto_tab 是一个可复用的 Word 表格填写系统。

## 命令

```bash
python -m src scan documents/6.docx --output dicts/6.json   # 扫描生成模板
python -m src fill dicts/6.json documents/6.docx results/6.docx   # 填表
```

## 包结构

```
auto_tab/
├── src/
│   ├── _office/       ← 解包/打包工具（从 docx skill 复制，自包含）
│   ├── scanner.py     ← 扫描表格结构，提取标签
│   ├── engine.py      ← 查字典填值，不分析表格结构
│   ├── cli.py         ← 命令行入口
│   └── __main__.py
├── dicts/             ← 每个表的 JSON 字典
├── documents/         ← 原始 .docx
├── results/           ← 填写结果
└── CLAUDE.md
```

## 引擎逻辑

引擎不分析表格结构，只做一件事：遍历格子，拿文字查字典。

```
cell 有文字:
  ├─ 在 normal 里     → 填右邻，skip=1
  ├─ 在 header_index  → 批量填完所有数据行，skip=n_cols-1
  └─ 都不在           → 跳过
```

## 扫描器标签判定

1. **普通标签** — 格子有文字，右邻格为空
2. **表头标签** — 格子有文字，且（右邻格有文字 或 行末）。向下找同列独立格（跳过 vMerge continue）。若为空则是表头标签。同行中间有非表头格时，先结算已收集的组再继续。

## JSON 字典格式

```jsonc
{
    "normal": {"姓名": "江月", "性别": "男"},
    "header_tables": [{
        "headers": ["学校", "起止时间", "是否最高学历"],
        "data": [["安庆一中", "2010-09/2013-06", "否"], [...]]
    }]
}
```

引擎用 `headers[0]` 做索引匹配。旧版扁平字典仍兼容。

## 依赖

- `lxml`
- `defusedxml`
- `src/_office/` 目录自带解包/打包脚本，无需外部 skill 依赖
