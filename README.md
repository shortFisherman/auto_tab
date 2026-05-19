# auto_tab

可复用的 Word 表格填写工具。

## 使用

```bash
# 1. 准备：扫描标签 + 处理重复
python -m src prepare documents/个人信息表.docx --output dicts/个人信息表.json

# 2. 打开 dicts/个人信息表.json，把空值填上

# 3. 运行：填表 + 还原标签
python -m src run dicts/个人信息表.json documents/个人信息表.docx results/个人信息表_filled.docx
```

两步完成。`prepare` 解包一次完成去重和扫描，`run` 解包一次完成填值和还原。

## 命令

```
python -m src prepare <input.docx> [--output <dict.json>]         # dedup + scan
python -m src run <dict.json> <input.docx> <output.docx>           # dedup + fill + undo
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

## 原理

- **dedup**：发现重复标签时加 `_2`、`_3` 后缀使其唯一
- **scan**：识别普通标签（右邻为空）和表头标签（右邻有字，下方独立格为空）
- **fill**：拿格子文字查字典，匹配则填入
- **undo**：填完后将标签后缀还原

## 项目结构

```
├── src/
│   ├── pipeline.py    ← 编排（prepare + run）
│   ├── dedup.py       ← 重复标签处理
│   ├── scanner.py     ← 标签扫描
│   ├── engine.py      ← 填表引擎
│   └── _office/       ← 解包/打包
├── dicts/             ← 字典
├── documents/         ← 原始 .docx
└── results/           ← 填写结果
```

## 依赖

Python 3.10+、`lxml`、`defusedxml`。无需 Word 应用程序。
