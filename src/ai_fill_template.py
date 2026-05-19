"""AI-powered template filling. Supports any OpenAI-compatible API."""

import json
import os

from openai import OpenAI

DEFAULT_BASE_URL = "https://api.deepseek.com"
DEFAULT_MODEL = "deepseek-chat"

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
    base_url: str = DEFAULT_BASE_URL,
    model: str = DEFAULT_MODEL,
) -> dict:
    """Read template JSON + info Markdown, call AI API, return filled dict.

    Args:
        template_path: Path to the JSON template file (from scanner).
        info_md_path: Path to the Markdown info document.
        api_key: API key for the AI service.
        base_url: API base URL (default: DeepSeek).
        model: Model name (default: deepseek-chat).

    Returns:
        Filled dict with the same structure as the template.

    Raises:
        ValueError: If api_key is empty.
        FileNotFoundError: If template or info file doesn't exist.
        RuntimeError: If API call fails after retries.
    """
    if not api_key:
        raise ValueError("AI_API_KEY is required")

    if not os.path.exists(template_path):
        raise FileNotFoundError(f"Template not found: {template_path}")

    if not os.path.exists(info_md_path):
        raise FileNotFoundError(f"Info document not found: {info_md_path}")

    with open(template_path, "r", encoding="utf-8") as f:
        template = json.load(f)

    with open(info_md_path, "r", encoding="utf-8") as f:
        info_text = f.read()

    client = OpenAI(api_key=api_key, base_url=base_url)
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
                    "API authentication failed. "
                    "Check your AI_API_KEY environment variable."
                ) from e
            if attempt == 0:
                continue
            raise RuntimeError(f"API call failed: {e}") from e
