"""config モジュールのスモークテスト。インポートと基本機能を検証する。"""

import os
import tempfile

import pytest

from pr2m_export.config import DEFAULTS, REQUIRED_KEYS, load_config


class TestConfigImport:
    """config モジュールのインポートと定数の検証。"""

    def test_import_module(self):
        """モジュールが正常にインポートできることを検証する。"""
        from pr2m_export import config

        assert hasattr(config, "load_config")
        assert hasattr(config, "DEFAULTS")
        assert hasattr(config, "REQUIRED_KEYS")

    def test_defaults_defined(self):
        """デフォルト設定値が定義されていることを検証する。"""
        assert "output_dir" in DEFAULTS
        assert "max_retries" in DEFAULTS
        assert "state" in DEFAULTS

    def test_required_keys_defined(self):
        """必須項目が定義されていることを検証する。"""
        assert "base_url" in REQUIRED_KEYS
        assert "token" in REQUIRED_KEYS
        assert "repo" in REQUIRED_KEYS


class TestLoadConfig:
    """load_config 関数の基本動作検証。"""

    def test_cli_args_override_defaults(self):
        """CLI引数がデフォルト値を上書きすることを検証する。"""
        cli_args = {
            "base_url": "http://example.com",
            "token": "my-token",
            "repo": "projects/PROJ/repos/my-repo",
            "output_dir": "custom_output",
        }
        config = load_config(cli_args)

        assert config["output_dir"] == "custom_output"
        assert config["base_url"] == "http://example.com"

    def test_defaults_applied(self):
        """CLI引数で未指定の項目にデフォルト値が適用されることを検証する。"""
        cli_args = {
            "base_url": "http://example.com",
            "token": "my-token",
            "repo": "projects/PROJ/repos/my-repo",
        }
        config = load_config(cli_args)

        assert config["output_dir"] == DEFAULTS["output_dir"]
        assert config["max_retries"] == DEFAULTS["max_retries"]
        assert config["state"] == DEFAULTS["state"]

    def test_none_cli_args_ignored(self):
        """CLI引数の None 値が無視されることを検証する。"""
        cli_args = {
            "base_url": "http://example.com",
            "token": "my-token",
            "repo": "projects/PROJ/repos/my-repo",
            "output_dir": None,
        }
        config = load_config(cli_args)

        # None は無視され、デフォルト値が適用される
        assert config["output_dir"] == DEFAULTS["output_dir"]

    def test_missing_required_keys_exits(self):
        """必須項目不足時に SystemExit が送出されることを検証する。"""
        cli_args = {
            "base_url": "http://example.com",
            # token と repo が未指定
        }
        with pytest.raises(SystemExit):
            load_config(cli_args)

    def test_config_file_loading(self, tmp_path):
        """設定ファイルが正常に読み込まれることを検証する。"""
        config_file = tmp_path / "test_config.yaml"
        config_file.write_text(
            "base_url: http://from-file.com\n"
            "token: file-token\n"
            "repo: projects/P/repos/R\n",
            encoding="utf-8",
        )

        cli_args = {}
        config = load_config(cli_args, config_path=str(config_file))

        assert config["base_url"] == "http://from-file.com"
        assert config["token"] == "file-token"

    def test_cli_overrides_config_file(self, tmp_path):
        """CLI引数が設定ファイルの値を上書きすることを検証する。"""
        config_file = tmp_path / "test_config.yaml"
        config_file.write_text(
            "base_url: http://from-file.com\n"
            "token: file-token\n"
            "repo: projects/P/repos/R\n"
            "output_dir: file-output\n",
            encoding="utf-8",
        )

        cli_args = {"output_dir": "cli-output"}
        config = load_config(cli_args, config_path=str(config_file))

        # CLI引数が設定ファイルの値を上書きする
        assert config["output_dir"] == "cli-output"
        # 設定ファイルの値はそのまま使用される
        assert config["base_url"] == "http://from-file.com"

    def test_invalid_yaml_exits(self, tmp_path):
        """不正なYAMLファイルで SystemExit が送出されることを検証する。"""
        config_file = tmp_path / "bad_config.yaml"
        config_file.write_text("invalid: yaml: content: [unclosed", encoding="utf-8")

        cli_args = {
            "base_url": "http://example.com",
            "token": "my-token",
            "repo": "projects/P/repos/R",
        }
        with pytest.raises(SystemExit):
            load_config(cli_args, config_path=str(config_file))

    def test_empty_yaml_file(self, tmp_path):
        """空のYAMLファイルが空辞書として扱われることを検証する。"""
        config_file = tmp_path / "empty_config.yaml"
        config_file.write_text("", encoding="utf-8")

        cli_args = {
            "base_url": "http://example.com",
            "token": "my-token",
            "repo": "projects/P/repos/R",
        }
        # 空ファイルはエラーにならず、CLI引数とデフォルトで動作する
        config = load_config(cli_args, config_path=str(config_file))
        assert config["base_url"] == "http://example.com"
