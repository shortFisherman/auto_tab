# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

auto_tab 是一个可复用的 Word 表格填写系统。核心思路：扫描 .docx 提取标签 → 生成 JSON 字典 → 引擎查字典填值。

**scan_labels.py** 负责分析表格结构（vMerge、右邻格状态、向下查找独立格），输出带分类的 JSON 模板。

**fill_engine.py** 不做任何结构分析。它只做一件事：遍历每个格子，拿里面的文字去字典里查。字典告诉它该干什么。

## 工作流

```
scan_labels.py xxx.docx --output dicts/xxx.json   →  生成标签模板
          ↓  （人工或大模型填值）
fill_engine.py dicts/xxx.json xxx.docx results/xxx.docx   →  把值写进 docx
```

## 文件结构

| 文件 | 用途 |
|------|------|
| `scan_labels.py` | 扫描 .docx 结构，输出 JSON 字典模板 |
| `fill_engine.py` | 读入字典，遍历表格，查字典填值。不分析表格结构 |
| `dicts/*.json` | 每个表的字典（空白模板或已填值） |
| `word_document/*.docx` | 原始表格 |
| `results/` | 填写结果 |

## 引擎逻辑

引擎不关心格子的字体、格式、合并、右邻是否为空。它只做一次查找：

```
遍历每个格子:
  txt = 格子里的文字
  if txt in normal_dict   → 填右邻，跳过右邻
  if txt in header_index  → 批量填完所有数据行，跳过同行剩余格
  else                    → 跳过（区域标题、复选框、已填内容等）
```

`header_index` 以每个 header_table 的第一个 header 为键。引擎识别到「学校」→ 查出整组 → 按列号直接从 data 二维数组往下方空格填入。

## scan_labels 标签判定规则

1. **普通标签** — 格子有文字，且右邻格为空
2. **表头标签** — 格子有文字，且（右邻格有文字 或 当前格在行末）。然后向下找同列的独立格（跳过 vMerge continue）。若该独立格为空，则是表头标签。同一行的表头标签会被收集为一组，并统计下方数据行数

vMerge continue 格永远不参与判断。

## JSON 字典格式

```jsonc
{
    "normal": {
        "姓名": "江月",          // 标签 → 值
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

`normal` 和 `header_tables` 都可省略。旧版扁平字典（`{"姓名": "江月"}`）仍然兼容。引擎用第一个 header 做索引匹配，所以 `headers[0]` 必须准确。

## 依赖

脚本依赖 docx skill 中的解包/打包工具，路径：
`~/.claude/plugins/cache/anthropic-agent-skills/document-skills/2c7ec5e78b8e/skills/docx/scripts/office/`

以及 `lxml` 库。不需要 python-docx 或其他 Word 相关库。
