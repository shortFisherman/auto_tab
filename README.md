# auto_tab

可复用的 Word 表格填写工具。

## 使用

```bash
# 1. 准备：解包 → 去重 → 扫描标签 → 生成字典模板
python -m src prepare documents/个人信息表.docx --output dicts/个人信息表.json

# 2. 打开 dicts/个人信息表.json，把空值填上

# 3. 运行：将填好的字典写入表格 → 打包结果
python -m src run dicts/个人信息表.json documents/个人信息表.docx results/个人信息表_filled.docx
```

全程只有一次解包（prepare）和一次打包（run）。`prepare` 会将去重后的状态缓存在 `.cache/` 目录，`run` 直接复用，打包后自动删除缓存。

### AI 自动填写（推荐）

设置 DeepSeek API Key，然后一条命令搞定：

```bash
python -m src auto documents/个人信息表.docx info.md --output results/个人信息表_filled.docx
```

AI 会根据 info.md 的内容自动填写 form 标签。原则：可精简不可新增 — 日期格式可以适配，但绝不编造信息。

需要 `DEEPSEEK_API_KEY` 环境变量：

```bash
set DEEPSEEK_API_KEY=sk-xxx        # Windows
export DEEPSEEK_API_KEY=sk-xxx     # Linux/Mac
```

也可在项目根目录创建 `.env` 文件：`DEEPSEEK_API_KEY=sk-xxx`

## 命令

```
python -m src auto <input.docx> <info.md> --output <output.docx> [-q]   # 一条龙：准备 + AI 填写 + 打包
python -m src prepare <input.docx> [--output <dict.json>] [-q]          # 解包 + 去重 + 扫描
python -m src run <dict.json> <input.docx> <output.docx> [-q]            # 填表 + 还原 + 打包
```

`-q` / `--quiet` 隐藏逐格填写日志，只显示关键信息。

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

- **解包/打包**：通过 `_office/unpack.py` 和 `_office/pack.py` 处理 .docx（本质是 ZIP）
- **dedup**：遍历所有格子文字，发现重复就加 `_2`、`_3` 后缀使其唯一，并保存映射到 `dicts/XXX_renames.json`
- **scan**：识别普通标签（右邻为空）和表头标签（右邻有字，下方独立格为空），生成字典模板
- **fill**：拿格子文字查字典，匹配则填入；普通标签填右邻，表头标签批量填下方数据行
- **undo**：填完后按 renames 映射将后缀还原
- **原文档零写入**：打包结果只写入 `results/`，原文档完全只读

## 项目结构

```
├── src/
│   ├── pipeline.py    ← 编排层（prepare + run，管理缓存生命周期）
│   ├── dedup.py       ← 重复文本处理
│   ├── scanner.py     ← 标签扫描
│   ├── fill.py        ← 填表引擎
│   ├── _xml_utils.py  ← 共享 XML 工具
│   ├── cli.py         ← CLI 入口
│   └── _office/       ← 解包/打包
├── dicts/             ← 字典模板 + 填写 + renames
├── documents/         ← 原始 .docx
├── results/           ← 填写结果
└── .cache/            ← 解包缓存（prepare 创建，run 后自动删除）
```

## 依赖

Python 3.10+、`lxml`、`defusedxml`。无需 Word 应用程序。
