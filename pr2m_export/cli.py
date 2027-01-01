"""CLIエントリポイント。PR情報取得からMarkdown出力までのフロー制御を担当する。"""

from __future__ import annotations

import argparse
import sys
from typing import Any, Dict, List, NoReturn

from pr2m_export.config import load_config
from pr2m_export.http_client import HttpClient
from pr2m_export.markdown_writer import MarkdownWriter
from pr2m_export.okf_writer import OkfWriter
from pr2m_export.providers.base import BaseProvider
from pr2m_export.providers.bitbucket_dc import BitbucketDCProvider
from pr2m_export.providers.github import GitHubProvider
from pr2m_export.providers.github_enterprise import GitHubEnterpriseProvider

# 有効なプロバイダ名の定数
_VALID_PROVIDERS = {"github", "github-enterprise", "bitbucket-dc"}

# 有効な出力形式の定数（markdown: 従来の結合形式、okf: OKF v0.3 バンドル形式）
_VALID_OUTPUT_FORMATS = {"markdown", "okf"}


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
        "--output-format",
        type=str,
        default=None,
        help="出力形式（markdown, okf）",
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
    parser.add_argument(
        "--provider",
        type=str,
        default=None,
        help="プロバイダ種別（github, github-enterprise, bitbucket-dc）",
    )
    parser.add_argument(
        "--preview",
        action="store_true",
        default=False,
        help="最初のPR情報のみ取得しプレビュー表示",
    )

    return parser.parse_args()


def _select_provider(config: Dict[str, Any], http_client: HttpClient) -> BaseProvider:
    """プロバイダを選択・生成する。

    選択方式:
      1. config["provider"] が指定されている場合 → 明示指定に従う
      2. config["provider"] が未指定の場合 → base_url パターンで自動判定

    Args:
        config: マージ済み設定辞書
        http_client: HTTP通信クライアント

    Returns:
        選択されたプロバイダインスタンス

    Raises:
        SystemExit: 不正なプロバイダ名が指定された場合
    """
    provider_name = config.get("provider")
    base_url = config["base_url"]

    # 明示指定がある場合
    if provider_name is not None:
        return _create_provider_by_name(provider_name, config, http_client)

    # URL自動判定
    return _detect_provider_by_url(base_url, config, http_client)


def _create_provider_by_name(provider_name: str, config: Dict[str, Any], http_client: HttpClient) -> BaseProvider:
    """プロバイダ名に基づいてインスタンスを生成する。

    Args:
        provider_name: プロバイダ識別名
        config: マージ済み設定辞書
        http_client: HTTP通信クライアント

    Returns:
        生成されたプロバイダインスタンス

    Raises:
        SystemExit: 不正なプロバイダ名が指定された場合
    """
    if provider_name not in _VALID_PROVIDERS:
        _error_exit(
            phenomenon="不明なプロバイダが指定されました",
            cause=("provider に指定できる値は github, github-enterprise, bitbucket-dc のいずれかです"),
            remediation=("--provider オプションまたは設定ファイルの provider 値を修正してください"),
        )

    if provider_name == "github":
        return GitHubProvider(
            http_client=http_client,
            base_url="https://api.github.com",
            repo=config["repo"],
            state=config.get("state", "merged"),
            pr_ids=config.get("pr_ids"),
        )

    if provider_name == "github-enterprise":
        return GitHubEnterpriseProvider(
            http_client=http_client,
            base_url=config["base_url"],
            repo=config["repo"],
            state=config.get("state", "merged"),
            pr_ids=config.get("pr_ids"),
        )

    # provider_name == "bitbucket-dc"
    return BitbucketDCProvider(
        http_client=http_client,
        base_url=config["base_url"],
        repo=config["repo"],
        state=config.get("state", "MERGED"),
        pr_ids=config.get("pr_ids"),
    )


def _detect_provider_by_url(base_url: str, config: Dict[str, Any], http_client: HttpClient) -> BaseProvider:
    """base_url パターンに基づいてプロバイダを自動判定・生成する。

    判定ルール:
      1. "github.com" を含む → GitHubProvider
      2. "/api/v3" を含むが "github.com" を含まない → GitHubEnterpriseProvider
      3. それ以外 → BitbucketDCProvider

    Args:
        base_url: APIベースURL
        config: マージ済み設定辞書
        http_client: HTTP通信クライアント

    Returns:
        生成されたプロバイダインスタンス
    """
    if "github.com" in base_url:
        return GitHubProvider(
            http_client=http_client,
            base_url="https://api.github.com",
            repo=config["repo"],
            state=config.get("state", "merged"),
            pr_ids=config.get("pr_ids"),
        )

    if "/api/v3" in base_url:
        return GitHubEnterpriseProvider(
            http_client=http_client,
            base_url=base_url,
            repo=config["repo"],
            state=config.get("state", "merged"),
            pr_ids=config.get("pr_ids"),
        )

    # デフォルト: Bitbucket DC
    return BitbucketDCProvider(
        http_client=http_client,
        base_url=base_url,
        repo=config["repo"],
        state=config.get("state", "MERGED"),
        pr_ids=config.get("pr_ids"),
    )


def _output_format(config: Dict[str, Any]) -> str:
    """設定から出力形式を取り出し検証する。

    Args:
        config: マージ済み設定辞書

    Returns:
        正規化された出力形式（"markdown" または "okf"）

    Raises:
        SystemExit: 不正な出力形式が指定された場合
    """
    value = config.get("output_format", "markdown")
    normalized = str(value).strip().lower() if value is not None else ""
    if normalized not in _VALID_OUTPUT_FORMATS:
        _error_exit(
            phenomenon="不明な出力形式が指定されました",
            cause="output_format に指定できる値は markdown, okf のいずれかです",
            remediation="--output-format オプションまたは設定ファイルの output_format 値を修正してください",
        )
    return normalized


def _provider_name(provider: BaseProvider, config: Dict[str, Any]) -> str:
    """OKF の x-pr2m-provider に書くプロバイダ識別名を決める。"""
    name = getattr(provider, "_provider_name", None)
    if isinstance(name, str) and name:
        return name
    configured = config.get("provider")
    if isinstance(configured, str) and configured:
        return configured.replace("-", "_")
    return ""


def _complete_pr(
    detail: Dict[str, Any],
    comments: List[Dict[str, Any]],
    review_comments: List[Dict[str, Any]],
    diff: str,
    provider: BaseProvider,
    config: Dict[str, Any],
) -> Dict[str, Any]:
    """PR詳細・コメント・差分を1つの辞書にまとめる。

    OKF 出力向けの追加キー（url 等）は、プロバイダが返さない場合は空値で補う。
    """
    return {
        "id": detail["id"],
        "title": detail["title"],
        "description": detail["description"],
        "state": detail["state"],
        "author": detail["author"],
        "created_date": detail["created_date"],
        "url": detail.get("url", ""),
        "updated_date": detail.get("updated_date", ""),
        "merged_date": detail.get("merged_date", ""),
        "labels": detail.get("labels", []),
        "repository": detail.get("repository") or config.get("repo", ""),
        "provider": detail.get("provider") or _provider_name(provider, config),
        "comments": comments,
        "review_comments": review_comments,
        "diff": diff,
    }


def _error_exit(phenomenon: str, cause: str, remediation: str) -> NoReturn:
    """エラーメッセージを標準エラー出力に表示して終了コード1で終了する。

    Args:
        phenomenon: 現象の説明
        cause: 原因の説明
        remediation: 対処方法
    """
    message = f"[エラー] {phenomenon}\n  現象: {phenomenon}\n  原因: {cause}\n  対処: {remediation}"
    print(message, file=sys.stderr)
    sys.exit(1)


def _run_preview(
    provider: BaseProvider,
    config: Dict[str, Any],
    pr_list: List[Dict[str, Any]],
) -> None:
    """プレビューモードの実行。

    PR一覧の最初の1件のみ詳細取得し、Markdown変換してstdoutに出力する。
    ファイルへの書き込みは行わない。

    Args:
        provider: Gitサービスプロバイダインスタンス
        config: マージ済み設定辞書
        pr_list: PR一覧（list_pull_requests の結果）
    """
    print(
        "プレビューモード: 最初のPR情報を取得して表示します",
        file=sys.stderr,
    )

    if not pr_list:
        _error_exit(
            phenomenon="プレビュー対象のPRが存在しません",
            cause="PR一覧の取得結果が0件です",
            remediation="--state や --pr-id の指定を確認してください",
        )

    # 最初の1件のみ処理
    target_pr = pr_list[0]
    pr_id = target_pr["id"]

    # PR詳細取得（エラー処理は通常モードと同一）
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

    complete_pr = _complete_pr(detail, comments, review_comments, diff, provider, config)
    repo_name = config["repo"]

    if _output_format(config) == "okf":
        # OKF形式のプレビューは、最初のPRの概念文書のみを表示する。
        # バンドルの index.md はプレビューには含まれない。
        print(
            "OKF形式: 最初のPRの概念文書のみ表示します（index.md は含まれません）",
            file=sys.stderr,
        )
        print(OkfWriter().format_pr_document(complete_pr, repo_name=repo_name))
        return

    # Markdown生成（通常モードと同一ロジック）
    writer = MarkdownWriter()
    header = f"# {repo_name} Pull Requests\n"
    markdown = header + writer._format_pr(complete_pr)

    # stdout に出力（ファイルへの書き込みは行わない）
    print(markdown)


def _run_normal(
    provider: BaseProvider,
    config: Dict[str, Any],
    pr_list: List[Dict[str, Any]],
) -> None:
    """通常モード（進捗表示付き）の実行。

    PR一覧の全件について詳細取得し、進捗表示を行いながら
    MarkdownWriter でファイル出力する。

    Args:
        provider: Gitサービスプロバイダインスタンス
        config: マージ済み設定辞書
        pr_list: PR一覧（list_pull_requests の結果）
    """
    from pr2m_export.progress import ProgressDisplay

    progress = ProgressDisplay(total=len(pr_list))
    progress.start()

    pull_requests: List[Dict[str, Any]] = []
    for i, pr in enumerate(pr_list, start=1):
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

        complete_pr = _complete_pr(detail, comments, review_comments, diff, provider, config)
        pull_requests.append(complete_pr)

        progress.update(current=i, pr_id=pr_id, pr_title=detail["title"])

    progress.finish()

    # ライター生成（出力形式で切り替え）
    # OKF形式はPRごとに1ファイルのため、max_mb によるファイル分割は適用しない。
    writer: Any
    if _output_format(config) == "okf":
        writer = OkfWriter(
            output_dir=config.get("output_dir", "output"),
            stop_threshold_mb=config.get("stop_threshold_mb"),
            overwrite=config.get("overwrite", False),
        )
    else:
        writer = MarkdownWriter(
            output_dir=config.get("output_dir", "output"),
            max_mb=config.get("max_mb"),
            stop_threshold_mb=config.get("stop_threshold_mb"),
            overwrite=config.get("overwrite", False),
        )

    # Markdown 出力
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

    # 正常完了メッセージを stdout に表示
    if output_files:
        # 累計上限で打ち切った場合に取得済み全件と表示しないよう、
        # ライターが実際に収録したPR数を使う
        exported_count = getattr(writer, "exported_pr_count", 0)
        if not isinstance(exported_count, int) or exported_count <= 0:
            # 収録件数が取れない場合のフォールバック
            # （OKF形式は index.md の分を除いた概念文書数が収録PR数）
            if _output_format(config) == "okf":
                exported_count = len(output_files) - 1
            else:
                exported_count = len(pull_requests)
        print(f"エクスポート完了: {len(output_files)} ファイル, {exported_count} PR")
        if exported_count < len(pull_requests):
            print(f"  累計上限のため {len(pull_requests) - exported_count} PR は未収録です")
        for file_path in output_files:
            print(f"  {file_path}")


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

    # 3.5 出力形式の検証（API取得前に不正な指定を弾く）
    _output_format(config)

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

    # 6.5 プレビューモード分岐
    is_preview = config.get("preview", False)

    if is_preview:
        _run_preview(provider, config, pr_list)
    else:
        _run_normal(provider, config, pr_list)


if __name__ == "__main__":
    main()
