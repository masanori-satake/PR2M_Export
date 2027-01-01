"""設定管理モジュール。YAML設定ファイルとCLI引数をマージする。"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

# デフォルト設定値
DEFAULTS: Dict[str, Any] = {
    "output_dir": "output",
    "max_retries": 3,
    "state": "MERGED",
    "output_format": "markdown",
}

# 必須項目
REQUIRED_KEYS: List[str] = ["base_url", "token", "repo"]


def load_config(
    cli_args: Dict[str, Any],
    config_path: Optional[str] = None,
) -> Dict[str, Any]:
    """設定ファイルとCLI引数をマージした設定を返す。

    優先順位: CLI引数 > 設定ファイル > デフォルト

    Args:
        cli_args: argparse で解析されたCLI引数（Noneの項目は未指定とみなす）
        config_path: --config で指定されたパス（省略時はCWD検索）

    Returns:
        マージ済み設定辞書

    Raises:
        SystemExit: YAML構文エラーまたは必須項目不足時
    """
    # 設定ファイルの読み込み
    file_config = _load_file_config(config_path)

    # マージ: デフォルト → 設定ファイル → CLI引数（None を除外）
    merged: Dict[str, Any] = {}
    merged.update(DEFAULTS)
    merged.update(file_config)

    # CLI引数から None でない値のみをマージ
    for key, value in cli_args.items():
        if value is not None:
            merged[key] = value

    # 必須項目の検証
    _validate_required(merged)

    return merged


def _find_config_file(config_path: Optional[str]) -> Optional[Path]:
    """設定ファイルのパスを解決する。

    検索順: --config 指定パス → カレントディレクトリの pr2m_config.yaml
    """
    if config_path is not None:
        path = Path(config_path)
        if path.is_file():
            return path
        return None

    # カレントディレクトリの pr2m_config.yaml を検索
    cwd_config = Path.cwd() / "pr2m_config.yaml"
    if cwd_config.is_file():
        return cwd_config

    return None


def _load_file_config(config_path: Optional[str]) -> Dict[str, Any]:
    """設定ファイルを読み込み辞書として返す。

    ファイルが見つからない場合は空辞書を返す。
    YAML構文エラー時は「現象・原因・対処」形式でエラー出力して終了する。

    Args:
        config_path: --config で指定されたパス（省略時はCWD検索）

    Returns:
        設定ファイルの内容を辞書として返す
    """
    found_path = _find_config_file(config_path)
    if found_path is None:
        return {}

    try:
        with open(found_path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except yaml.YAMLError as e:
        _yaml_error_exit(found_path, e)

    # 空ファイルの場合は空辞書として扱う
    if data is None:
        return {}

    # 辞書以外の場合もエラー
    if not isinstance(data, dict):
        print(
            "[エラー] 設定ファイルの形式が不正です\n"
            f"  現象: {found_path} の内容が辞書形式ではありません\n"
            "  原因: 設定ファイルのトップレベルが key: value 形式になっていません\n"
            "  対処: 設定ファイルを key: value 形式で記述してください",
            file=sys.stderr,
        )
        raise SystemExit(1)

    return data


def _validate_required(config: Dict[str, Any]) -> None:
    """必須項目の存在を検証する。不足時は SystemExit を送出する。"""
    missing = [key for key in REQUIRED_KEYS if not config.get(key)]
    if missing:
        missing_names = ", ".join(missing)
        print(
            "[エラー] 必須項目が不足しています\n"
            f"  現象: 以下の必須項目が設定されていません: {missing_names}\n"
            "  原因: 設定ファイルまたはCLI引数で必須項目が指定されていません\n"
            "  対処: 設定ファイルに記載するか、CLI引数で --base-url, --token, --repo を指定してください",
            file=sys.stderr,
        )
        raise SystemExit(1)


def _yaml_error_exit(file_path: Path, error: yaml.YAMLError) -> None:
    """YAML構文エラー時に「現象・原因・対処」形式でエラー出力して終了する。"""
    print(
        "[エラー] 設定ファイルの読み込みに失敗しました\n"
        f"  現象: {file_path} のYAML構文が不正です\n"
        f"  原因: {error}\n"
        "  対処: YAML構文を確認し、インデントやコロンの後のスペースを修正してください",
        file=sys.stderr,
    )
    raise SystemExit(1)
