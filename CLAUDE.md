# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

auto_tab 是一个可复用的 Word 表格填写系统。五个核心模块：

| 模块 | 职责 |
|------|------|
| `pipeline.py` | 编排层：prepare（解包→去重→扫描）和 run（填表→还原→打包），控制缓存生命周期 |
| `dedup.py` | 纯文本去重：收集所有格子文字，重复的加 `_2`、`_3` 后缀，事后还原 |
| `scanner.py` | 分析表格结构，识别普通标签和表头标签，生成字典模板 |
| `fill.py` | 查字典填值，不分析表格结构 |
| `ai_fill_template.py` | 调用 OpenAI 兼容 API，根据 Markdown 信息文档自动填写字典模板 |

`_xml_utils.py` 提供共享的 XML 工具函数（`qn`、`cell_text`、`cell_is_empty`、`is_vmerge_continue`）。

## 包结构

```
src/
├── pipeline.py          ← 编排层（prepare + run，控制缓存生命周期）
├── dedup.py             ← 重复文本处理
├── scanner.py           ← 表格结构分析
├── fill.py              ← 字典查填
├── ai_fill_template.py  ← AI 自动填表
├── _xml_utils.py        ← 共享 XML 工具
├── cli.py               ← CLI 入口
├── __init__.py / __main__.py
└── _office/             ← 解包/打包脚本（自包含）
```

## 流程

全程只有一次解包、一次打包，原文档零写入：

```bash
# 推荐：一条龙
python -m src auto documents/模板.docx info/信息.md --output results/结果.docx

# 高级：手动三步
python -m src prepare documents/模板.docx --output dicts/模板.json  # 1. 生成模板
# 2. 编辑或 AI 填写 dicts/模板.json
python -m src run dicts/模板.json documents/模板.docx results/结果.docx  # 3. 打包
```

## dedup 逻辑

两遍扫描，不做任何标签识别：

1. 第一遍：遍历所有表格的所有格子，收集全部文字到列表，统计出现次数
2. 第二遍：对出现次数 >1 的文字，第 2 次起加 `_2`、`_3` 后缀，保存映射到 `dicts/XXX_renames.json`

`undo()` 根据 renames 映射将后缀还原。

## 扫描器标签判定

1. **普通标签** — 格子有文字，右邻格为空，且右邻未被 header 认领
2. **表头标签** — 格子有文字，且（右邻格有文字 或 行末）。向下找同列独立格（跳过 vMerge continue）。若为空则是表头标签。单列表头（只有 1 个字段）不认，避免将普通标签的值误判为表头。

`_flush_header_group()` 统一结算逻辑，三处调用：行末、非表头格重置前、普通标签重置前。`claimed` 集合标记表头数据区域，防止普通标签重复认领。

## AI 填表

`ai_fill_template.py` 的核心约束：

- **可精简不可新增**：日期格式可以适配（`2026.01.01` → `2026.01`），但不能凭空添加信息文档中没有的内容
- **temperature=0**：确定性输出
- **单次请求**：不支持多轮对话
- **JSON 容错**：AI 返回非 JSON 时重试一次；返回字段与模板不一致时以模板为准裁剪

API 配置通过 `.env` 或环境变量：`AI_API_KEY`、`AI_BASE_URL`、`AI_MODEL`。兼容任何 OpenAI 兼容 API。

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

- `lxml`、`defusedxml`、`openai`、`python-dotenv`
- `src/_office/` 自带解包打包脚本

## 规则

- **禁止自动 git commit**：所有 `git commit` 操作必须由用户手动执行，不可代理。
