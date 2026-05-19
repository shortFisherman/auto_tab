# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

auto_tab 是一个可复用的 Word 表格填写系统。四个核心模块各司其职：

| 模块 | 职责 |
|------|------|
| `pipeline.py` | 编排层：prepare（解包→去重→扫描）和 run（填表→还原→打包），控制缓存生命周期 |
| `dedup.py` | 纯文本去重：收集所有格子文字，重复的加 `_2`、`_3` 后缀，事后还原 |
| `scanner.py` | 分析表格结构，识别普通标签和表头标签，生成字典模板 |
| `fill.py` | 查字典填值，不分析表格结构 |

`_xml_utils.py` 提供共享的 XML 工具函数（`qn`、`cell_text`、`cell_is_empty`、`is_vmerge_continue`）。

## 流程

全程只有一次解包、一次打包，原文档零写入：

```bash
# 1. 准备：解包 → 去重 → 扫描 → 生成模板，保留缓存
python -m src prepare documents/个人信息表.docx --output dicts/个人信息表.json

# 2. 直接在 dicts/个人信息表.json 中填入值（人工或大模型）

# 3. 运行：读字典填表 → 还原标签 → 打包 → 清理缓存
python -m src run dicts/个人信息表.json documents/个人信息表.docx results/个人信息表_filled.docx
```

`prepare` 解包后将去重后的内容缓存在 `.cache/` 目录，`run` 直接复用，打包后自动清理缓存。

`-q` / `--quiet` 可隐藏逐格填写日志。

## 包结构

```
src/
├── pipeline.py    ← 编排层（prepare + run，控制缓存生命周期）
├── dedup.py       ← 重复文本处理
├── scanner.py     ← 表格结构分析
├── fill.py        ← 字典查填
├── _xml_utils.py  ← 共享 XML 工具
├── cli.py         ← CLI 入口
├── __init__.py / __main__.py
└── _office/       ← 解包/打包脚本（自包含）
```

## dedup 逻辑

两遍扫描，不做任何标签识别：

1. 第一遍：遍历所有表格的所有格子，收集全部文字到列表，统计出现次数
2. 第二遍：对出现次数 >1 的文字，第 2 次起加 `_2`、`_3` 后缀，保存映射到 `dicts/XXX_renames.json`

`undo()` 根据 renames 映射将后缀还原。

## 扫描器标签判定

1. **普通标签** — 格子有文字，右邻格为空，且右邻未被 header 认领
2. **表头标签** — 格子有文字，且（右邻格有文字 或 行末）。向下找同列独立格（跳过 vMerge continue）。若为空则是表头标签。同行中间有非表头格时先结算已收集的组。表头认领的区域通过 `claimed` 集合防止普通标签重复认领。

## 引擎逻辑

引擎不关心表格结构。只遍历格子、拿文字查字典：

```
cell 有文字:
  ├─ 在 normal 里     → 填右邻，skip=1
  ├─ 在 header_index  → 批量填所有数据行，skip=n_cols-1
  └─ 不在            → 跳过
```

`header_index` 用 `headers[0]` 做键索引。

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

旧版扁平字典（只有 normal）仍兼容。

## 依赖

- `lxml`
- `defusedxml`
- `src/_office/` 自带解包打包脚本
