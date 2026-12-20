import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.config import get_openfda_api_key, load_env_file


class TestConfig(unittest.TestCase):
    def test_load_env_file_reads_key_value_and_strips_quotes(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            env_path = Path(tmp_dir) / ".env"
            env_path.write_text(
                "\n".join([
                    "# sample comment",
                    "",
                    'OPENFDA_API_KEY="abc123"',
                    "OTHER_KEY='xyz'",
                ]),
                encoding="utf-8",
            )
            with patch.dict(os.environ, {}, clear=True):
                load_env_file(env_path)
                self.assertEqual(os.environ.get("OPENFDA_API_KEY"), "abc123")
                self.assertEqual(os.environ.get("OTHER_KEY"), "xyz")

    def test_existing_env_var_takes_precedence_over_env_file(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            env_path = Path(tmp_dir) / ".env"
            env_path.write_text("OPENFDA_API_KEY=from_file\n", encoding="utf-8")
            with patch.dict(os.environ, {"OPENFDA_API_KEY": "from_env"}, clear=True):
                self.assertEqual(get_openfda_api_key(env_path), "from_env")

    def test_get_openfda_api_key_returns_none_when_missing_or_blank(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            env_path = Path(tmp_dir) / ".env"
            env_path.write_text("OPENFDA_API_KEY=   \n", encoding="utf-8")
            with patch.dict(os.environ, {}, clear=True):
                self.assertIsNone(get_openfda_api_key(env_path))

    def test_load_env_file_missing_path_does_not_raise(self):
        missing = Path("does_not_exist_12345.env")
        load_env_file(missing)


if __name__ == "__main__":
    unittest.main()
