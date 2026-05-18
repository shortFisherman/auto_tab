# auto_tab

可复用的 Word 表格填写工具。扫描 .docx 提取标签 → 填字典 → 引擎写回表格。

## 快速开始

```bash
# 完整流程
python -m src dedup  documents/个人信息表.docx                          # 1. 处理重复标签
python -m src scan   documents/个人信息表.docx --output dicts/个人信息表.json  # 2. 生成字典模板
# 打开 dicts/个人信息表.json，把空值填上
python -m src fill   dicts/个人信息表.json documents/个人信息表.docx results/个人信息表_filled.docx  # 3. 填表
python -m src dedup  --undo results/个人信息表_filled.docx dicts/个人信息表_renames.json  # 4. 还原标签
python -m src dedup  --undo documents/个人信息表.docx dicts/个人信息表_renames.json           # 5. 还原原文档
```

## 命令

```
python -m src dedup  <input.docx>                                  # 处理重复标签（原地修改）
python -m src dedup  --undo <docx> <renames.json>                  # 还原标签
python -m src scan   <input.docx> [--output <dict.json>]           # 生成字典模板
python -m src fill   <dict.json> <input.docx> <output.docx>        # 填表
```

## 字典格式

```json
{
    "normal": {
        "姓名": "江月",
        "性别": "男"
    },
    "header_tables": [
        {
            "headers": ["学校", "起止时间", "是否最高学历"],
            "data": [
                ["安庆一中", "2010-09/2013-06", "否"],
                ["合肥工大", "2013-09/2017-06", "是"]
            ]
        }
    ]
}
```

`normal` — 普通标签（标签→值）。`header_tables` — 表头+多行数据。两者都可省略。旧版扁平字典兼容。

## 原理

- **dedup**：发现重复标签时，在文档中给标签加 `_2`、`_3` 后缀使其唯一，事后还原
- **scan**：分析表格结构，识别普通标签（右邻为空）和表头标签（右邻有字，下方独立格为空）
- **fill**：不分析表格结构，只遍历格子、查字典、填值

## 依赖

Python 3.10+、`lxml`、`defusedxml`。无需 Word 应用程序。

## 项目结构

```
├── src/
│   ├── dedup.py       ← 重复标签处理
│   ├── scanner.py     ← 标签扫描
│   ├── engine.py      ← 填表引擎
│   ├── cli.py         ← 命令行入口
│   └── _office/       ← 解包/打包工具
├── dicts/             ← 字典
├── documents/         ← 原始 .docx
└── results/           ← 填写结果
```
