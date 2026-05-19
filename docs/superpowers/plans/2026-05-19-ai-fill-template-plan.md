# AI 填表模块实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 新增 `auto` 子命令，端到端自动填表：prepare → AI 填字典 → run，一条命令完成。

**Architecture:** 新增 `src/ai_fill_template.py`（AI 交互），修改 `src/cli.py`（auto 子命令），零侵入现有模块。通过 `openai` 库兼容 DeepSeek API，环境变量 `DEEPSEEK_API_KEY` 管理密钥。

**Tech Stack:** Python 3.10+, openai, pytest, unittest.mock

---

## 文件结构

| 操作 | 文件 | 职责 |
|------|------|------|
| 新增 | `src/ai_fill_template.py` | AI 填表核心：提示词构造、API 调用、JSON 校验合并 |
| 新增 | `tests/__init__.py` | 测试包标记 |
| 新增 | `tests/test_ai_fill_template.py` | 单元测试 |
| 修改 | `src/cli.py` | 新增 `auto` 子命令 |

现有模块（`pipeline.py`、`fill.py`、`scanner.py`、`dedup.py`）零改动。

---

### Task 1: 搭建测试基础设施

**Files:**
- Create: `tests/__init__.py`
- Create: `tests/test_ai_fill_template.py`（空文件占位）

- [ ] **Step 1: 创建 tests 目录和空文件**

```bash
mkdir tests
```

创建 `tests/__init__.py`：

```python
# auto_tab test suite
```

创建空的 `tests/test_ai_fill_template.py`：

```python
# Tests for src/ai_fill_template.py
```

- [ ] **Step 2: 验证 pytest 可运行**

```bash
pytest tests/ -v
```

Expected: 0 tests collected, no errors.

- [ ] **Step 3: Commit**

```bash
git add tests/__init__.py tests/test_ai_fill_template.py
git commit -m "chore: add test infrastructure"
```

---

### Task 2: 编写 ai_fill_template 单元测试（TDD - RED 阶段）

**Files:**
- Modify: `tests/test_ai_fill_template.py`

- [ ] **Step 1: 写入全部测试代码**

替换 `tests/test_ai_fill_template.py` 内容为：

```python
import json
import pytest
from unittest.mock import MagicMock, patch

from src.ai_fill_template import (
    _build_user_prompt,
    _validate_and_merge,
    ai_fill_template,
    SYSTEM_PROMPT,
)


class TestSystemPrompt:
    def test_contains_key_rules(self):
        assert "可精简不可新增" in SYSTEM_PROMPT
        assert "只输出完整的 JSON" in SYSTEM_PROMPT
        assert "禁止编造" in SYSTEM_PROMPT


class TestBuildUserPrompt:
    def test_includes_both_template_and_info(self):
        template = {"normal": {"姓名": ""}}
        info = "# 个人信息\n- 姓名：张三"

        prompt = _build_user_prompt(template, info)

        assert "## 信息文档" in prompt
        assert "张三" in prompt
        assert "## JSON 模板" in prompt
        assert '"姓名"' in prompt

    def test_formats_header_tables_in_template(self):
        template = {
            "normal": {},
            "header_tables": [{
                "headers": ["学校", "时间"],
                "data": [["", ""]]
            }]
        }
        info = "nothing"

        prompt = _build_user_prompt(template, info)

        assert "学校" in prompt
        assert "header_tables" in prompt


class TestValidateAndMerge:
    def test_fills_normal_fields_from_filled(self):
        template = {"normal": {"姓名": "", "性别": ""}}
        filled = {"normal": {"姓名": "张三", "性别": "男"}}

        result = _validate_and_merge(template, filled)

        assert result["normal"]["姓名"] == "张三"
        assert result["normal"]["性别"] == "男"

    def test_empty_string_for_missing_normal_field(self):
        template = {"normal": {"姓名": "", "性别": ""}}
        filled = {"normal": {"姓名": "张三"}}

        result = _validate_and_merge(template, filled)

        assert result["normal"]["姓名"] == "张三"
        assert result["normal"]["性别"] == ""

    def test_strips_extra_normal_fields_not_in_template(self):
        template = {"normal": {"姓名": ""}}
        filled = {"normal": {"姓名": "张三", "年龄": "25", "电话": "123"}}

        result = _validate_and_merge(template, filled)

        assert result["normal"] == {"姓名": "张三"}
        assert "年龄" not in result["normal"]

    def test_merges_header_table_data_completely(self):
        template = {
            "normal": {},
            "header_tables": [{
                "headers": ["学校", "时间"],
                "data": [["", ""], ["", ""]]
            }]
        }
        filled = {
            "normal": {},
            "header_tables": [{
                "headers": ["学校", "时间"],
                "data": [["北大", "2020-2024"], ["清华", "2016-2020"]]
            }]
        }

        result = _validate_and_merge(template, filled)

        assert result["header_tables"][0]["data"] == [
            ["北大", "2020-2024"],
            ["清华", "2016-2020"]
        ]

    def test_header_table_partial_fill_leaves_rest_empty(self):
        template = {
            "normal": {},
            "header_tables": [{
                "headers": ["学校", "时间"],
                "data": [["", ""], ["", ""]]
            }]
        }
        filled = {
            "normal": {},
            "header_tables": [{
                "headers": ["学校", "时间"],
                "data": [["北大", ""]]
            }]
        }

        result = _validate_and_merge(template, filled)

        assert result["header_tables"][0]["data"] == [
            ["北大", ""],
            ["", ""]
        ]

    def test_header_table_ai_returns_fewer_rows_than_template(self):
        template = {
            "normal": {},
            "header_tables": [{
                "headers": ["学校", "时间"],
                "data": [["", ""], ["", ""], ["", ""]]
            }]
        }
        filled = {
            "normal": {},
            "header_tables": [{
                "headers": ["学校", "时间"],
                "data": [["北大", "2020"]]
            }]
        }

        result = _validate_and_merge(template, filled)

        assert len(result["header_tables"][0]["data"]) == 3
        assert result["header_tables"][0]["data"][0] == ["北大", "2020"]
        assert result["header_tables"][0]["data"][1] == ["", ""]

    def test_handles_template_without_header_tables(self):
        template = {"normal": {"姓名": ""}}
        filled = {"normal": {"姓名": "张三"}}

        result = _validate_and_merge(template, filled)

        assert result["normal"]["姓名"] == "张三"
        assert "header_tables" in result


class TestAiFillTemplate:
    def test_raises_when_api_key_empty(self, tmp_path):
        template = tmp_path / "t.json"
        template.write_text('{"normal": {}}', encoding='utf-8')
        info = tmp_path / "i.md"
        info.write_text('# Info', encoding='utf-8')

        with pytest.raises(ValueError, match="DEEPSEEK_API_KEY"):
            ai_fill_template(str(template), str(info), api_key="")

    def test_raises_when_template_file_missing(self):
        with pytest.raises(FileNotFoundError, match="Template"):
            ai_fill_template("no_such_file.json", "info.md", api_key="sk-xxx")

    def test_raises_when_info_file_missing(self, tmp_path):
        template = tmp_path / "t.json"
        template.write_text('{"normal": {}}', encoding='utf-8')

        with pytest.raises(FileNotFoundError, match="Info"):
            ai_fill_template(str(template), "no_such.md", api_key="sk-xxx")

    def test_calls_api_and_returns_filled_dict(self, tmp_path):
        template = tmp_path / "t.json"
        template.write_text(
            '{"normal": {"姓名": "", "性别": ""}}',
            encoding='utf-8'
        )
        info = tmp_path / "i.md"
        info.write_text('# Info\n- 姓名：张三\n- 性别：男', encoding='utf-8')

        mock_msg = MagicMock()
        mock_msg.content = '{"normal": {"姓名": "张三", "性别": "男"}}'
        mock_choice = MagicMock()
        mock_choice.message = mock_msg
        mock_resp = MagicMock()
        mock_resp.choices = [mock_choice]

        with patch("src.ai_fill_template.OpenAI") as MockClient:
            mock_client = MagicMock()
            mock_client.chat.completions.create.return_value = mock_resp
            MockClient.return_value = mock_client

            result = ai_fill_template(
                str(template), str(info), api_key="sk-test"
            )

        assert result["normal"]["姓名"] == "张三"
        assert result["normal"]["性别"] == "男"
        # Verify API called with expected params
        call_kwargs = mock_client.chat.completions.create.call_args.kwargs
        assert call_kwargs["model"] == "deepseek-chat"
        assert call_kwargs["temperature"] == 0

    def test_retries_once_on_invalid_json(self, tmp_path):
        template = tmp_path / "t.json"
        template.write_text('{"normal": {"姓名": ""}}', encoding='utf-8')
        info = tmp_path / "i.md"
        info.write_text('# Info', encoding='utf-8')

        bad_msg = MagicMock()
        bad_msg.content = "好的，我来填写：\n这不是 JSON"
        bad_choice = MagicMock()
        bad_choice.message = bad_msg
        bad_resp = MagicMock()
        bad_resp.choices = [bad_choice]

        good_msg = MagicMock()
        good_msg.content = '{"normal": {"姓名": "张三"}}'
        good_choice = MagicMock()
        good_choice.message = good_msg
        good_resp = MagicMock()
        good_resp.choices = [good_choice]

        with patch("src.ai_fill_template.OpenAI") as MockClient:
            mock_client = MagicMock()
            mock_client.chat.completions.create.side_effect = [
                bad_resp, good_resp
            ]
            MockClient.return_value = mock_client

            result = ai_fill_template(
                str(template), str(info), api_key="sk-test"
            )

        assert result["normal"]["姓名"] == "张三"
        assert mock_client.chat.completions.create.call_count == 2

    def test_raises_after_two_invalid_json_attempts(self, tmp_path):
        template = tmp_path / "t.json"
        template.write_text('{"normal": {"姓名": ""}}', encoding='utf-8')
        info = tmp_path / "i.md"
        info.write_text('# Info', encoding='utf-8')

        bad_msg = MagicMock()
        bad_msg.content = "not json"
        bad_choice = MagicMock()
        bad_choice.message = bad_msg
        bad_resp = MagicMock()
        bad_resp.choices = [bad_choice]

        with patch("src.ai_fill_template.OpenAI") as MockClient:
            mock_client = MagicMock()
            mock_client.chat.completions.create.return_value = bad_resp
            MockClient.return_value = mock_client

            with pytest.raises(RuntimeError, match="invalid JSON"):
                ai_fill_template(
                    str(template), str(info), api_key="sk-test"
                )

    def test_raises_on_authentication_error(self, tmp_path):
        template = tmp_path / "t.json"
        template.write_text('{"normal": {"姓名": ""}}', encoding='utf-8')
        info = tmp_path / "i.md"
        info.write_text('# Info', encoding='utf-8')

        import openai

        with patch("src.ai_fill_template.OpenAI") as MockClient:
            mock_client = MagicMock()
            mock_client.chat.completions.create.side_effect = (
                openai.AuthenticationError(
                    "401", response=MagicMock(), body=None
                )
            )
            MockClient.return_value = mock_client

            with pytest.raises(RuntimeError, match="authentication"):
                ai_fill_template(
                    str(template), str(info), api_key="sk-bad"
                )
```

- [ ] **Step 2: 运行测试，确认全部 FAIL（函数不存在）**

```bash
pytest tests/test_ai_fill_template.py -v
```

Expected: 16 tests, all fail with `ModuleNotFoundError: No module named 'src.ai_fill_template'` or `ImportError`.

- [ ] **Step 3: Commit**

```bash
git add tests/test_ai_fill_template.py
git commit -m "test: add ai_fill_template unit tests (RED)"
```

---

### Task 3: 实现 ai_fill_template.py（TDD - GREEN 阶段）

**Files:**
- Create: `src/ai_fill_template.py`

- [ ] **Step 1: 创建模块文件**

创建 `src/ai_fill_template.py`：

```python
"""AI-powered template filling using DeepSeek API."""

import json
import os

from openai import OpenAI

DEEPSEEK_BASE_URL = "https://api.deepseek.com"

SYSTEM_PROMPT = """\
你是一个表单填写助手。根据用户提供的个人信息文档，填写 JSON 模板中的空值。

规则：
1. 只输出完整的 JSON，不要任何解释、注释或 Markdown 标记
2. 所有字段值必须来源于信息文档。可精简不可新增：例如文档写 "2026.01.01"，表单只要求年月，可填 "2026.01"；但如果文档没有提到某项信息，则保持空字符串 ""
3. 禁止编造、推测、补全任何信息
4. normal 中的键是表单标签，值为填写内容
5. header_tables 中的 data 是二维数组，每行对应一条记录"""


def _build_user_prompt(template: dict, info_text: str) -> str:
    """Construct the user prompt with info document and JSON template."""
    template_json = json.dumps(template, ensure_ascii=False, indent=4)
    return f"""## 信息文档

{info_text}

## JSON 模板

{template_json}

请根据信息文档填写模板中的空值，只输出填写后的完整 JSON。"""


def _validate_and_merge(template: dict, filled: dict) -> dict:
    """Merge filled values into template structure.

    Uses template as the authoritative source for field names and counts.
    Values from `filled` are copied in; missing fields stay as empty strings.
    Extra fields in `filled` not present in template are dropped.
    """
    result: dict = {"normal": {}, "header_tables": []}

    # Merge normal fields
    template_normals = template.get("normal", {})
    filled_normals = filled.get("normal", {})
    for key in template_normals:
        result["normal"][key] = filled_normals.get(key, "")

    # Merge header_tables
    for i, ht in enumerate(template.get("header_tables", [])):
        headers = ht.get("headers", [])
        n_rows = len(ht.get("data", []))
        n_cols = len(headers)

        merged = {"headers": list(headers), "data": []}

        filled_hts = filled.get("header_tables", [])
        filled_data = []
        if i < len(filled_hts):
            filled_data = filled_hts[i].get("data", [])

        for r in range(n_rows):
            row = []
            for c in range(n_cols):
                val = ""
                if r < len(filled_data) and c < len(filled_data[r]):
                    val = filled_data[r][c]
                row.append(val)
            merged["data"].append(row)

        result["header_tables"].append(merged)

    return result


def ai_fill_template(
    template_path: str,
    info_md_path: str,
    *,
    api_key: str,
    model: str = "deepseek-chat",
) -> dict:
    """Read template JSON + info Markdown, call DeepSeek, return filled dict.

    Args:
        template_path: Path to the JSON template file (from scanner).
        info_md_path: Path to the Markdown info document.
        api_key: DeepSeek API key.
        model: DeepSeek model name.

    Returns:
        Filled dict with the same structure as the template.

    Raises:
        ValueError: If api_key is empty.
        FileNotFoundError: If template or info file doesn't exist.
        RuntimeError: If API call fails after retries.
    """
    if not api_key:
        raise ValueError("DEEPSEEK_API_KEY is required")

    if not os.path.exists(template_path):
        raise FileNotFoundError(f"Template not found: {template_path}")

    if not os.path.exists(info_md_path):
        raise FileNotFoundError(f"Info document not found: {info_md_path}")

    with open(template_path, "r", encoding="utf-8") as f:
        template = json.load(f)

    with open(info_md_path, "r", encoding="utf-8") as f:
        info_text = f.read()

    client = OpenAI(api_key=api_key, base_url=DEEPSEEK_BASE_URL)
    user_prompt = _build_user_prompt(template, info_text)

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]

    for attempt in range(2):
        try:
            response = client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=0,
            )
            content = response.choices[0].message.content
            filled = json.loads(content)
            return _validate_and_merge(template, filled)

        except json.JSONDecodeError:
            if attempt == 0:
                messages.append({
                    "role": "user",
                    "content": "请只输出 JSON，不要包含任何其他内容。",
                })
                continue
            raise RuntimeError(
                "AI returned invalid JSON twice. "
                "Check the template file in dicts/ and retry."
            )

        except Exception as e:
            err_msg = str(e).lower()
            if "401" in err_msg or "403" in err_msg:
                raise RuntimeError(
                    "DeepSeek API authentication failed. "
                    "Check your DEEPSEEK_API_KEY environment variable."
                ) from e
            if attempt == 0:
                continue
            raise RuntimeError(f"DeepSeek API call failed: {e}") from e
```

- [ ] **Step 2: 运行测试，确认全部 PASS**

```bash
pytest tests/test_ai_fill_template.py -v
```

Expected: 16 passed.

- [ ] **Step 3: Commit**

```bash
git add src/ai_fill_template.py
git commit -m "feat: add ai_fill_template module"
```

---

### Task 4: 为 auto 子命令编写测试（TDD - RED 阶段）

**Files:**
- Create: `tests/test_cli.py`

- [ ] **Step 1: 编写 CLI 测试**

创建 `tests/test_cli.py`：

```python
"""Tests for CLI dispatch logic, excluding full pipeline runs."""
import os
import sys
import io
import pytest
from unittest.mock import patch, MagicMock

from src.cli import main


class TestAutoSubcommand:
    def test_auto_subcommand_exists(self):
        """Verify 'auto' is a registered subcommand."""
        with patch.object(sys, "argv", ["src", "auto", "-h"]):
            with pytest.raises(SystemExit) as exc:
                main()
            # argparse prints help and exits 0
            assert exc.value.code == 0

    def test_auto_exits_when_api_key_missing(self, tmp_path):
        """Auto command exits cleanly when DEEPSEEK_API_KEY is not set."""
        docx = tmp_path / "test.docx"
        docx.write_text("fake", encoding="utf-8")
        info = tmp_path / "info.md"
        info.write_text("# Info", encoding="utf-8")
        output = tmp_path / "out.docx"

        with patch.dict(os.environ, {}, clear=True):
            with patch.object(sys, "argv", [
                "src", "auto",
                str(docx), str(info),
                "--output", str(output),
            ]):
                with pytest.raises(SystemExit) as exc:
                    main()
                assert exc.value.code == 1

    def test_auto_wires_pipeline_calls(self, tmp_path):
        """Happy path: auto wires prepare -> ai fill -> run."""
        docx = tmp_path / "test.docx"
        docx.write_text("fake", encoding="utf-8")
        info = tmp_path / "info.md"
        info.write_text("# Info\n- 姓名：张三", encoding="utf-8")
        output = tmp_path / "out.docx"

        mock_template = {"normal": {"姓名": ""}, "header_tables": []}
        mock_filled = {"normal": {"姓名": "张三"}, "header_tables": []}

        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "sk-test"}):
            with patch("src.cli.do_prepare") as mock_prep:
                with patch("src.cli.do_run") as mock_run:
                    with patch("src.cli.ai_fill_template") as mock_ai:
                        mock_ai.return_value = mock_filled

                        with patch("builtins.open", MagicMock()):
                            with patch("src.cli.json") as mock_json:
                                with patch.object(sys, "argv", [
                                    "src", "auto",
                                    str(docx), str(info),
                                    "--output", str(output),
                                ]):
                                    main()

                mock_prep.assert_called_once()
                mock_ai.assert_called_once()
                mock_run.assert_called_once()
```

- [ ] **Step 2: 运行测试，确认 FAIL**

```bash
pytest tests/test_cli.py -v
```

Expected: `test_auto_subcommand_exists` FAIL (auto not registered), others error.

- [ ] **Step 3: Commit**

```bash
git add tests/test_cli.py
git commit -m "test: add auto subcommand CLI tests (RED)"
```

---

### Task 5: 实现 auto 子命令（TDD - GREEN 阶段）

**Files:**
- Modify: `src/cli.py`

- [ ] **Step 1: 修改 cli.py**

当前 `src/cli.py` 内容：
```python
"""Command-line interface for auto_tab."""
import argparse

from src.pipeline import do_prepare, do_run


def main() -> None:
    parser = argparse.ArgumentParser(prog='python -m src')
    sub = parser.add_subparsers(dest='command', required=True)

    prep = sub.add_parser('prepare', help='Unpack, dedup, scan -- generate dict template')
    prep.add_argument('input_docx', help='Path to input .docx file')
    prep.add_argument('--output', '-o', help='Path for output JSON template')
    prep.add_argument('--quiet', '-q', action='store_true', help='Suppress per-cell output')

    run = sub.add_parser('run', help='Fill, undo, pack -- produce filled .docx')
    run.add_argument('dict_path', help='Path to filled JSON dict')
    run.add_argument('input_docx', help='Path to input .docx file')
    run.add_argument('output_docx', help='Path for output .docx file')
    run.add_argument('--quiet', '-q', action='store_true', help='Suppress per-cell output')

    args = parser.parse_args()

    if args.command == 'prepare':
        do_prepare(args.input_docx, args.output, quiet=args.quiet)
    elif args.command == 'run':
        do_run(args.dict_path, args.input_docx, args.output_docx, quiet=args.quiet)


if __name__ == '__main__':
    main()
```

替换为：
```python
"""Command-line interface for auto_tab."""
import argparse
import json
import os
import sys

from dotenv import load_dotenv

from src.pipeline import do_prepare, do_run
from src.ai_fill_template import ai_fill_template


def _template_path(docx_path: str) -> str:
    basename = os.path.splitext(os.path.basename(docx_path))[0]
    return os.path.join('dicts', basename + '.json')


def _do_auto(
    input_docx: str,
    info_md: str,
    output_docx: str,
    *,
    model: str = "deepseek-chat",
    quiet: bool = False,
) -> None:
    """Prepare → AI fill template → Run, end to end."""
    load_dotenv()

    api_key = os.environ.get('DEEPSEEK_API_KEY', '')
    if not api_key:
        print('Error: DEEPSEEK_API_KEY environment variable is not set.', file=sys.stderr)
        print('Set it via: set DEEPSEEK_API_KEY=your-key  (Windows)', file=sys.stderr)
        print('         or: export DEEPSEEK_API_KEY=your-key  (Linux/Mac)', file=sys.stderr)
        sys.exit(1)

    if not os.path.exists(info_md):
        print(f'Error: Info document not found: {info_md}', file=sys.stderr)
        sys.exit(1)

    template_path = _template_path(input_docx)

    print(f'Step 1/3: Preparing template → {template_path}')
    do_prepare(input_docx, template_path, quiet=quiet)

    print(f'Step 2/3: AI filling template from {info_md} ...')
    filled = ai_fill_template(template_path, info_md, api_key=api_key, model=model)

    with open(template_path, 'w', encoding='utf-8') as f:
        json.dump(filled, f, ensure_ascii=False, indent=4)
    print(f'  Template filled ({len(filled.get("normal", {}))} normal + '
          f'{len(filled.get("header_tables", []))} header tables)')

    print(f'Step 3/3: Running fill → {output_docx}')
    do_run(template_path, input_docx, output_docx, quiet=quiet)


def main() -> None:
    parser = argparse.ArgumentParser(prog='python -m src')
    sub = parser.add_subparsers(dest='command', required=True)

    prep = sub.add_parser('prepare', help='Unpack, dedup, scan -- generate dict template')
    prep.add_argument('input_docx', help='Path to input .docx file')
    prep.add_argument('--output', '-o', help='Path for output JSON template')
    prep.add_argument('--quiet', '-q', action='store_true', help='Suppress per-cell output')

    run = sub.add_parser('run', help='Fill, undo, pack -- produce filled .docx')
    run.add_argument('dict_path', help='Path to filled JSON dict')
    run.add_argument('input_docx', help='Path to input .docx file')
    run.add_argument('output_docx', help='Path for output .docx file')
    run.add_argument('--quiet', '-q', action='store_true', help='Suppress per-cell output')

    auto = sub.add_parser('auto', help='End-to-end: prepare + AI fill + run')
    auto.add_argument('input_docx', help='Path to template .docx file')
    auto.add_argument('info_md', help='Path to Markdown info document')
    auto.add_argument('--output', '-o', required=True, help='Path for output .docx file')
    auto.add_argument('--model', default='deepseek-chat', help='DeepSeek model name')
    auto.add_argument('--quiet', '-q', action='store_true', help='Suppress per-cell output')

    args = parser.parse_args()

    if args.command == 'prepare':
        do_prepare(args.input_docx, args.output, quiet=args.quiet)
    elif args.command == 'run':
        do_run(args.dict_path, args.input_docx, args.output_docx, quiet=args.quiet)
    elif args.command == 'auto':
        _do_auto(
            args.input_docx, args.info_md, args.output,
            model=args.model, quiet=args.quiet,
        )


if __name__ == '__main__':
    main()
```

- [ ] **Step 2: 运行测试，确认 PASS**

```bash
pytest tests/test_cli.py -v
```

Expected: 3 passed.

- [ ] **Step 3: 运行全部测试，确认全部 PASS**

```bash
pytest tests/ -v
```

Expected: 19 passed (16 from test_ai_fill_template + 3 from test_cli).

- [ ] **Step 4: Commit**

```bash
git add src/cli.py
git commit -m "feat: add auto subcommand for end-to-end AI fill"
```

---

### Task 6: 验证与文档更新

**Files:**
- Modify: `README.md`

- [ ] **Step 1: 快速冒烟测试（手动）**

设置 API key 后运行帮助信息：

```bash
python -m src auto --help
```

Expected: 显示 auto 命令的用法和参数列表。

- [ ] **Step 2: 更新 README.md**

在 `## 使用` 章节末尾，`## 命令` 前面，新增 AI 自动填写说明：

在 README.md 中找到以下内容：
```markdown
## 命令
```

在其之前插入：
```markdown
### AI 自动填写（推荐）

设置 DeepSeek API Key，然后一条命令搞定：

```bash
# 准备信息文档 info.md
# 一条命令：准备 + AI 填写 + 打包
python -m src auto documents/个人信息表.docx info.md --output results/个人信息表_filled.docx
```

AI 会根据 info.md 的内容自动填写 form 标签。原则：可精简不可新增 — 日期格式可以适配，但绝不编造信息。

需要 `DEEPSEEK_API_KEY` 环境变量：

```bash
set DEEPSEEK_API_KEY=sk-xxx        # Windows
export DEEPSEEK_API_KEY=sk-xxx     # Linux/Mac
```

也可在项目根目录创建 `.env` 文件：`DEEPSEEK_API_KEY=sk-xxx`

```

- [ ] **Step 3: Commit**

```bash
git add README.md
git commit -m "docs: add AI auto-fill usage to README"
```
