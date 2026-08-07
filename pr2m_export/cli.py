"""CLIエントリポイント。PR情報取得からMarkdown出力までのフロー制御を担当する。"""

from __future__ import annotations

import argparse
import sys
from typing import Any, Dict, List, NoReturn

from pr2m_export.config import load_config
from pr2m_export.http_client import HttpClient
from pr2m_export.markdown_writer import MarkdownWriter
from pr2m_export.providers.base import BaseProvider
from pr2m_export.providers.bitbucket_dc import BitbucketDCProvider
from pr2m_export.providers.github import GitHubProvider


def _parse_args() -> argparse.Namespace:
    """コマンドライン引数を解析する。

    Returns:
        解析済みの引数名前空間
    """
    parser = argparse.ArgumentParser(
        description="PR情報をMarkdown形式でエクスポートする",
    )
    parser.add_argument(
        "--config",
        type=str,
        default=None,
        help="設定ファイルパス",
    )
    parser.add_argument(
        "--base-url",
        type=str,
        default=None,
        help="APIベースURL",
    )
    parser.add_argument(
        "--token",
        type=str,
        default=None,
        help="Bearerトークン",
    )
    parser.add_argument(
        "--repo",
        type=str,
        default=None,
        help="リポジトリパス",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default=None,
        help="出力先ディレクトリ",
    )
    parser.add_argument(
        "--max-mb",
        type=float,
        default=None,
        help="1ファイルあたりの最大サイズ（MB）",
    )
    parser.add_argument(
        "--stop-threshold-mb",
        type=float,
        default=None,
        help="累計出力上限（MB）",
    )
    parser.add_argument(
        "--proxy",
        type=str,
        default=None,
        help="プロキシURL",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        default=False,
        help="既存ファイル上書き",
    )
    parser.add_argument(
        "--state",
        type=str,
        default=None,
        help="PRステータスフィルタ",
    )
    parser.add_argument(
        "--pr-id",
        type=int,
        nargs="+",
        default=None,
        help="取得対象PR番号（複数可）",
    )

    return parser.parse_args()


def _select_provider(config: Dict[str, Any], http_client: HttpClient) -> BaseProvider:
    """base_url に基づいて適切なプロバイダを選択・生成する。

    Args:
        config: マージ済み設定辞書
        http_client: HTTP通信クライアント

    Returns:
        選択されたプロバイダインスタンス
    """
    base_url = config["base_url"]

    if "github.com" in base_url:
        return GitHubProvider(
            http_client=http_client,
            base_url="https://api.github.com",
            repo=config["repo"],
            state=config.get("state", "merged"),
            pr_ids=config.get("pr_ids"),
        )

    # デフォルト: Bitbucket DC
    return BitbucketDCProvider(
        http_client=http_client,
        base_url=config["base_url"],
        repo=config["repo"],
        state=config.get("state", "MERGED"),
        pr_ids=config.get("pr_ids"),
    )


def _error_exit(phenomenon: str, cause: str, remediation: str) -> NoReturn:
    """エラーメッセージを標準エラー出力に表示して終了コード1で終了する。

    Args:
        phenomenon: 現象の説明
        cause: 原因の説明
        remediation: 対処方法
    """
    message = (
        f"[エラー] {phenomenon}\n"
        f"  現象: {phenomenon}\n"
        f"  原因: {cause}\n"
        f"  対処: {remediation}"
    )
    print(message, file=sys.stderr)
    sys.exit(1)


def main() -> None:
    """CLIのメインエントリポイント。

    設定読込→プロバイダ生成→PR取得→Markdown出力の全体フローを制御する。
    """
    # 1. 引数解析
    args = _parse_args()

    # 2. 引数を辞書に変換（ハイフンをアンダースコアに置換）
    args_dict: Dict[str, Any] = {}
    for key, value in vars(args).items():
        # argparse は自動的にハイフンをアンダースコアに変換するが、
        # 念のため明示的に変換する
        normalized_key = key.replace("-", "_")
        args_dict[normalized_key] = value

    # config は設定ファイルパスとして別途扱う
    config_path = args_dict.pop("config", None)

    # overwrite=False の場合は None として扱わない（明示的な False を保持）
    # ただし store_true のデフォルト False は未指定と同等なので除外しない

    # 3. 設定読み込み（SystemExit はそのまま伝播）
    config = load_config(args_dict, config_path=config_path)

    # 4. HttpClient 生成
    http_client = HttpClient(
        token=config["token"],
        proxy=config.get("proxy"),
        max_retries=config.get("max_retries", 3),
    )

    # 5. プロバイダ選択
    provider = _select_provider(config, http_client)

    # 6. PR一覧取得
    try:
        pr_list = provider.list_pull_requests()
    except SystemExit:
        raise
    except Exception as exc:
        _error_exit(
            phenomenon="PR一覧の取得に失敗しました",
            cause=str(exc),
            remediation="base-url、リポジトリパス、トークンの設定を確認してください",
        )

    # 7. 各PRの詳細情報を取得してデータ構造を構築
    pull_requests: List[Dict[str, Any]] = []
    for pr in pr_list:
        pr_id = pr["id"]
        try:
            detail = provider.get_pull_request_detail(pr_id)
            comments = provider.get_comments(pr_id)
            review_comments = provider.get_review_comments(pr_id)
            diff = provider.get_diff(pr_id)
        except SystemExit:
            raise
        except Exception as exc:
            _error_exit(
                phenomenon=f"PR #{pr_id} の詳細情報取得に失敗しました",
                cause=str(exc),
                remediation="ネットワーク接続とAPI権限を確認してください",
            )

        # 完全なPRデータ構造を構築
        complete_pr: Dict[str, Any] = {
            "id": detail["id"],
            "title": detail["title"],
            "description": detail["description"],
            "state": detail["state"],
            "author": detail["author"],
            "created_date": detail["created_date"],
            "comments": comments,
            "review_comments": review_comments,
            "diff": diff,
        }
        pull_requests.append(complete_pr)

    # 8. MarkdownWriter 生成
    writer = MarkdownWriter(
        output_dir=config.get("output_dir", "output"),
        max_mb=config.get("max_mb"),
        stop_threshold_mb=config.get("stop_threshold_mb"),
        overwrite=config.get("overwrite", False),
    )

    # 9. Markdown 出力
    repo_name = config["repo"]
    try:
        output_files = writer.write(repo_name, pull_requests)
    except SystemExit:
        raise
    except Exception as exc:
        _error_exit(
            phenomenon="Markdown出力に失敗しました",
            cause=str(exc),
            remediation="出力先ディレクトリのアクセス権限とディスク容量を確認してください",
        )

    # 10. 正常完了メッセージを stdout に表示
    if output_files:
        print(
            f"エクスポート完了: {len(output_files)} ファイル, "
            f"{len(pull_requests)} PR"
        )
        for file_path in output_files:
            print(f"  {file_path}")


if __name__ == "__main__":
    main()
