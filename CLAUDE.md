# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

auto_tab 是一个可复用的 Word 表格填写系统。三个核心模块各司其职：

| 模块 | 职责 |
|------|------|
| `dedup.py` | 处理重复标签（加后缀唯一化 → 事后还原） |
| `scanner.py` | 分析表格结构，提取标签，生成字典模板 |
| `engine.py` | 查字典填值，不分析表格结构 |

## 命令

```bash
python -m src dedup  documents/6.docx                    # 处理重复标签（原地修改，产生 _renames.json）
python -m src scan   documents/6.docx --output dicts/6.json  # 生成模板
python -m src fill   dicts/6.json documents/6.docx results/6.docx  # 填表
python -m src dedup  --undo results/6.docx dicts/6_renames.json   # 还原结果标签
python -m src dedup  --undo documents/6.docx dicts/6_renames.json # 还原原文档标签
```

## 包结构

```
src/
├── dedup.py       ← 重复标签处理
├── scanner.py     ← 表格结构分析
├── engine.py      ← 字典查填
├── cli.py         ← CLI 入口
├── __init__.py / __main__.py
└── _office/       ← 解包/打包脚本（自包含）
```

## 引擎逻辑

引擎不关心表格结构。只遍历格子、拿文字查字典：

```
cell 有文字:
  ├─ 在 normal 里     → 填右邻，skip=1
  ├─ 在 header_index  → 批量填所有数据行，skip=n_cols-1
  └─ 不在            → 跳过
```

## 扫描器标签判定

1. **普通标签** — 格子有文字，右邻格为空，且右邻未被 header 认领
2. **表头标签** — 格子有文字，且（右邻格有文字 或 行末）。向下找同列独立格（跳过 vMerge continue）。若为空则是表头标签。同行中间有非表头格时先结算已收集的组。表头认领的区域通过 `claimed` 集合防止普通标签重复认领。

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
- `src/_office/` 自带解包打包脚本
