"""GitHub Enterprise プロバイダ。GitHubProvider を継承し、ベースURL構築のみ変更する。"""

from __future__ import annotations

from typing import Optional

from pr2m_export.http_client import HttpClient
from pr2m_export.providers.github import GitHubProvider


class GitHubEnterpriseProvider(GitHubProvider):
    """GitHub Enterprise（オンプレミス版）用プロバイダ。

    GitHubProvider を継承し、ベースURL構築ロジックのみをオーバーライドする。
    GitHub Enterprise REST API v3 は github.com 版と同一のエンドポイントパスを持つが、
    ベースURLが https://{hostname}/api/v3 形式となる。
    """

    # OKF の x-pr2m-provider 等に使うプロバイダ識別名
    _provider_name = "github_enterprise"

    def __init__(
        self,
        http_client: HttpClient,
        base_url: str,
        repo: str,
        state: str = "merged",
        pr_ids: Optional[list[int]] = None,
    ) -> None:
        """GitHub Enterprise プロバイダを初期化する。

        GitHubProvider と異なり、base_url を固定値に変換せずそのまま使用する。

        Args:
            http_client: HTTP通信クライアント
            base_url: GitHub Enterprise API ベースURL
                      （例: https://github.example.com/api/v3）
            repo: リポジトリパス（{owner}/{repo} 形式）
            state: 取得対象PRステータス（merged, open, closed）
            pr_ids: 取得対象PR番号リスト（省略時は全PR）

        Raises:
            SystemExit: repo が {owner}/{repo} 形式でない場合
        """
        super().__init__(
            http_client=http_client,
            base_url=base_url,
            repo=repo,
            state=state,
            pr_ids=pr_ids,
        )
