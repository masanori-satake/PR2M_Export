"""GitHubEnterpriseProvider のプロパティテスト。"""

from unittest.mock import MagicMock

from hypothesis import given, assume, settings
from hypothesis import strategies as st

from pr2m_export.providers.github_enterprise import GitHubEnterpriseProvider


# --- Strategies ---

# base_url: https://{host}/api/v3 形式（末尾スラッシュ有無をランダムに付与）
_base_url_strategy = st.from_regex(
    r"https://[a-z][a-z0-9]*\.[a-z][a-z0-9]*\.[a-z]{2,6}(/[a-z0-9]+)*/?",
    fullmatch=True,
)

# owner/repo の各セグメント: 英字で始まり、英数字とハイフンで構成
_segment_strategy = st.from_regex(r"[a-zA-Z][a-zA-Z0-9\-]{0,20}", fullmatch=True)


class TestEndpointUrlConstruction:
    """エンドポイントURL構築の正確性プロパティテスト。

    **Validates: Requirements 1.2, 5.1, 5.2, 5.3**
    """

    @given(
        base_url=_base_url_strategy,
        owner=_segment_strategy,
        repo=_segment_strategy,
        pr_id=st.integers(min_value=1, max_value=99999),
    )
    @settings(max_examples=200)
    def test_no_double_slashes_in_endpoint_url(self, base_url, owner, repo, pr_id):
        """任意の base_url（末尾スラッシュ有無）と {owner}/{repo} の組合せで、
        構築されるURLのパス部分にダブルスラッシュが含まれないこと。

        **Validates: Requirements 1.2, 5.1, 5.2, 5.3**
        """
        # ownerとrepoが空でないことを保証
        assume(len(owner) > 0)
        assume(len(repo) > 0)

        # HTTP クライアントのモック
        mock_client = MagicMock()
        mock_client.get.return_value = {
            "number": pr_id,
            "title": "test",
            "body": "",
            "state": "open",
            "merged_at": None,
            "user": {"login": "user"},
            "created_at": "2024-01-01T00:00:00Z",
        }

        # GitHubEnterpriseProvider をインスタンス化
        provider = GitHubEnterpriseProvider(
            http_client=mock_client,
            base_url=base_url,
            repo=f"{owner}/{repo}",
        )

        # get_pull_request_detail を呼び出してURLの構築を発火
        provider.get_pull_request_detail(pr_id)

        # http_client.get に渡されたURLを取得
        called_url = mock_client.get.call_args[0][0]

        # プロトコル部分 (https://) を除いたパス部分を検証
        # "://" の直後からがホスト+パス
        after_scheme = called_url.split("://", 1)[1]

        # パス部分にダブルスラッシュが含まれないこと
        assert "//" not in after_scheme, (
            f"ダブルスラッシュが検出されました: {called_url}"
        )
