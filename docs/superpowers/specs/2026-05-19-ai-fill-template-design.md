# AI 填表模块设计

## 目标

用 AI 大模型替代人工填写字典。用户提供信息文档（Markdown），程序自动读取模板 JSON，调用 DeepSeek API 分析文档内容并填写字典。

## 核心原则

- **可精简，不可新增**：AI 可以在信息文档已有内容的范围内做合理适配（如 "2026.01.01" → "2026.01"），但不能凭空添加任何信息文档中不存在的内容。不明确或不存在的字段保持空字符串，禁止编造、推测、补全
- **确定性输出**：temperature=0，每次运行结果一致
- **不破现有流程**：`prepare` / `run` 命令不变，新增 `auto` 一条龙命令

## 使用方式

```bash
python -m src auto 模板.docx 信息.md --output 结果.docx
```

内部流程：

```
auto 模板.docx 信息.md --output 结果.docx
│
├─ 1. do_prepare() → 生成 dicts/XXX.json 模板
│
├─ 2. ai_fill_template() → 读取模板 + 信息.md → 调 DeepSeek → 覆盖写回 dicts/XXX.json
│     (renames 映射文件不动)
│
└─ 3. do_run(dicts/XXX.json, ...) → fill → undo → pack → 清理缓存
```

每一步有物证（dicts/ 下的 JSON 可查可改），`do_run` 签名不变，无临时文件。

## 模块架构

新增文件 `src/ai_fill_template.py`，修改 `src/cli.py`。

### ai_fill_template.py

```python
def ai_fill_template(template_path: str, info_md: str, *, api_key: str, model: str = "deepseek-chat") -> dict:
    """读取空模板 + Markdown 信息 → 调用 DeepSeek → 返回已填好的 dict"""
```

职责：
1. 从 `template_path` 读取空模板 JSON
2. 从 `info_md` 读取 Markdown 文档全文
3. 构造提示词，调用 DeepSeek API
4. 解析返回的 JSON，以模板为准校验字段
5. 返回填好的 dict（由调用方写回文件）

不碰文件写入，保持单一职责。调用方（CLI）负责读/写文件，本函数只做 AI 交互。

### cli.py 修改

新增 `auto` 子命令：

```
auto 模板.docx 信息.md --output 结果.docx [--model deepseek-chat] [-q]
```

逻辑：
1. 调 `do_prepare()` 生成模板
2. 调 `ai_fill_template()` 填模板
3. 将返回的 dict 写回模板文件（覆盖）
4. 调 `do_run()` 打包输出

## AI 提示词设计

### 系统提示词

```
你是一个表单填写助手。根据用户提供的个人信息文档，填写 JSON 模板中的空值。

规则：
1. 只输出完整的 JSON，不要任何解释、注释或 Markdown 标记
2. 所有字段值必须来源于信息文档。可精简不可新增：例如文档写 "2026.01.01"，表单只要求年月，可填 "2026.01"；但如果文档没有提到某项信息，则保持空字符串 ""
3. 禁止编造、推测、补全任何信息
4. normal 中的键是表单标签，值为填写内容
5. header_tables 中的 data 是二维数组，每行对应一条记录
```

### 用户提示词结构

```
## 信息文档

{info_md 全文}

## JSON 模板

{template_json}

请根据信息文档填写模板中的空值，只输出填写后的完整 JSON。
```

## API 配置

- Base URL: `https://api.deepseek.com`
- 默认模型: `deepseek-chat`
- API Key: 环境变量 `DEEPSEEK_API_KEY`
- 通过 `openai` 库调用（OpenAI 兼容接口）

## 错误处理

| 环节 | 错误 | 处理 |
|------|------|------|
| 启动 | `DEEPSEEK_API_KEY` 未设置 | 立即退出，提示设置环境变量 |
| API 调用 | 网络超时 | 重试 1 次 |
| API 调用 | 401/403（Key 无效/额度不足） | 立即退出 + 明确提示 |
| AI 返回 | 不是合法 JSON | 重试 1 次，在提示词中强调「只输出 JSON」 |
| AI 返回 | 字段缺失 / 多余 | 以模板为准裁剪（多的忽略，少的补空） |
| 信息文档 | 文件不存在 | 立即退出 + 提示 |

## 测试策略

1. **单元测试** `ai_fill_template` — mock OpenAI 客户端，验证提示词构造、JSON 解析、字段校验
2. **集成测试** — 用真实 DeepSeek API 对简单模板 + 简短信息文档做端到端验证
3. **边界测试**
   - 信息文档中完全没有匹配内容 → 所有字段保持 `""`
   - 信息文档中有部分匹配 → 只填匹配的
   - header_tables 中 data 行数不确定时 AI 应自行判断
   - AI 返回非法 JSON → 重试后仍失败应报错退出

## 不做的事

- 不支持多轮对话（一次请求完成填表）
- 不支持 AI 模型切换为本地模型（仅 DeepSeek API）
- 不修改 `do_prepare` / `do_run` 签名
- 不自动修正 AI 填错的内容（人工 review dicts/ 下的 JSON 后再 run）
