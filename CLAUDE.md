# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

auto_tab 是一个可复用的 Word 表格填写系统。核心思路：扫描 .docx 提取标签 → 生成 JSON 字典 → 引擎把值写回表格。引擎和扫描器是纯规则的 Python 脚本，永远不改；每次填新表只需要换 JSON 字典。

## 工作流

```
scan_labels.py xxx.docx --output dicts/xxx.json   →  生成标签模板
          ↓  （人工或大模型填值）
fill_engine.py dicts/xxx.json xxx.docx results/xxx.docx   →  把值写进 docx
```

## 文件结构

| 文件 | 用途 |
|------|------|
| `scan_labels.py` | 扫描 .docx，输出 JSON 字典模板（分 normal 和 header_tables 两类） |
| `fill_engine.py` | 读入填好的字典，遍历表格，匹配标签并填入 |
| `dicts/*.json` | 每个表的字典（空白模板或已填值） |
| `word_document/*.docx` | 原始表格 |
| `results/` | 填写结果 |

## 标签判定规则

`scan_labels.py` 和 `fill_engine.py` 共用同一套规则：

1. **普通标签** — 格子有文字，且右邻格为空 → 右邻格用 `dict["normal"][标签文字]` 填入

2. **表头标签** — 格子有文字，且（右邻格有文字 或 当前格在行末）。然后向下找同列的独立格（跳过 vMerge continue），直到找到一个非延续格。若该独立格为空，则当前格是表头标签。同一行的表头标签会被收集为一组，与 `header_tables` 中的某条按 headers 精确匹配，匹配成功后下方数据行按列号从 `data` 二维数组中取值填入

3. vMerge continue 格永远不填（它们是纵向合并的延续，内容存在上方的 vMerge restart 格里）

## JSON 字典格式

```jsonc
{
    "normal": {
        "姓名": "江月",          // 标签 → 值（扁平键值对）
        "性别": "男"
    },
    "header_tables": [
        {
            "headers": ["学校", "起止时间", "是否最高学历"],   // 列序
            "data": [
                ["安庆一中", "2010-09/2013-06", "否"],        // 第 0 行
                ["合肥工大", "2013-09/2017-06", "是"]         // 第 1 行
            ]
        }
    ]
}
```

`normal` 和 `header_tables` 都可省略。旧版扁平字典（`{"姓名": "江月"}` 这种）仍然兼容。`data` 数组的长度决定表头下方填几行，每个内层数组的长度和顺序对应 `headers`。

## 依赖

脚本依赖 docx skill 中的解包/打包工具，路径：
`~/.claude/plugins/cache/anthropic-agent-skills/document-skills/2c7ec5e78b8e/skills/docx/scripts/office/`

以及 `lxml` 库。不需要 python-docx 或其他 Word 相关库。
