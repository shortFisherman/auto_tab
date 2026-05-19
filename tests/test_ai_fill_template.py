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

        with pytest.raises(ValueError, match="AI_API_KEY"):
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
        # Verify OpenAI client created with correct params
        client_kwargs = MockClient.call_args.kwargs
        assert client_kwargs["api_key"] == "sk-test"
        assert client_kwargs["base_url"] == "https://api.deepseek.com"
        # Verify completion call params
        call_kwargs = mock_client.chat.completions.create.call_args.kwargs
        assert call_kwargs["model"] == "deepseek-chat"
        assert call_kwargs["temperature"] == 0

    def test_uses_custom_base_url_and_model(self, tmp_path):
        template = tmp_path / "t.json"
        template.write_text('{"normal": {"姓名": ""}}', encoding='utf-8')
        info = tmp_path / "i.md"
        info.write_text('# Info', encoding='utf-8')

        mock_msg = MagicMock()
        mock_msg.content = '{"normal": {"姓名": "张三"}}'
        mock_choice = MagicMock()
        mock_choice.message = mock_msg
        mock_resp = MagicMock()
        mock_resp.choices = [mock_choice]

        with patch("src.ai_fill_template.OpenAI") as MockClient:
            mock_client = MagicMock()
            mock_client.chat.completions.create.return_value = mock_resp
            MockClient.return_value = mock_client

            ai_fill_template(
                str(template), str(info),
                api_key="sk-test",
                base_url="https://api.openai.com/v1",
                model="gpt-4o",
            )

        client_kwargs = MockClient.call_args.kwargs
        assert client_kwargs["base_url"] == "https://api.openai.com/v1"
        call_kwargs = mock_client.chat.completions.create.call_args.kwargs
        assert call_kwargs["model"] == "gpt-4o"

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
