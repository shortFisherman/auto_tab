"""Tests for CLI dispatch logic, excluding full pipeline runs."""
import os
import sys
import pytest
from unittest.mock import patch, MagicMock

from src.cli import main


class TestAutoSubcommand:
    def test_auto_subcommand_exists(self):
        """Verify 'auto' is a registered subcommand."""
        with patch.object(sys, "argv", ["src", "auto", "-h"]):
            with pytest.raises(SystemExit) as exc:
                main()
            assert exc.value.code == 0

    def test_auto_exits_when_api_key_missing(self, tmp_path):
        """Auto command exits cleanly when AI_API_KEY is not set."""
        docx = tmp_path / "test.docx"
        docx.write_text("fake", encoding="utf-8")
        info = tmp_path / "info.md"
        info.write_text("# Info", encoding="utf-8")
        output = tmp_path / "out.docx"

        with patch("src.cli.load_dotenv"):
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

        mock_filled = {"normal": {"姓名": "张三"}, "header_tables": []}

        with patch("src.cli.load_dotenv"):
            with patch.dict(os.environ, {"AI_API_KEY": "sk-test"}):
                with patch("src.cli.do_prepare") as mock_prep:
                    with patch("src.cli.do_run") as mock_run:
                        with patch("src.cli.ai_fill_template") as mock_ai:
                            mock_ai.return_value = mock_filled

                            with patch("builtins.open", MagicMock()):
                                with patch("src.cli.json"):
                                    with patch.object(sys, "argv", [
                                        "src", "auto",
                                        str(docx), str(info),
                                        "--output", str(output),
                                    ]):
                                        main()

                mock_prep.assert_called_once()
                mock_ai.assert_called_once()
                mock_run.assert_called_once()
