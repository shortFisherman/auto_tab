# auto_tab

可复用的 Word 表格填写工具。扫描 .docx 提取标签 → 填字典 → 引擎写回表格。引擎不关心字体、格式、合并单元格，只做一件事：**拿格子里的文字去字典里查，查到了就填。**

## 快速开始

```bash
# 1. 扫描表格，生成字典模板
python -m src scan documents/个人信息表.docx --output dicts/个人信息表.json

# 2. 打开 dicts/个人信息表.json，把空值填上

# 3. 填入表格
python -m src fill dicts/个人信息表.json documents/个人信息表.docx results/个人信息表_filled.docx
```

## 字典格式

```json
{
    "normal": {
        "姓名": "江月",
        "性别": "男",
        "年龄": "28"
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

`normal` 是普通标签（一行一个值），`header_tables` 是表头+多行数据。两者都可省略。旧版扁平字典 `{"姓名": "江月"}` 仍兼容。

## 原理

扫描器分析表格结构，识别两类标签：

- **普通标签**：格子有文字，右邻格为空
- **表头标签**：格子有文字，右邻格有文字（或行末），且下方同列独立格为空

引擎不做任何结构分析，只遍历格子、查字典、填值。

## 依赖

- Python 3.10+
- `lxml`
- `defusedxml`

无需 python-docx、无需 Word 应用程序。

## 项目结构

```
├── src/
│   ├── scanner.py     ← 扫描标签
│   ├── engine.py      ← 填表引擎
│   ├── cli.py         ← 命令行入口
│   └── _office/       ← 解包/打包工具
├── dicts/             ← 字典
├── documents/         ← 原始 .docx
└── results/           ← 填写结果
```
