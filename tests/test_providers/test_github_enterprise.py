"""GitHubEnterpriseProvider のユニットテスト。"""

from unittest.mock import MagicMock

import pytest

from pr2m_export.providers.base import BaseProvider
from pr2m_export.providers.github import GitHubProvider
from pr2m_export.providers.github_enterprise import GitHubEnterpriseProvider


class TestGitHubEnterpriseProviderImport:
    """GitHubEnterpriseProvider のインポートと継承のテスト。"""

    def test_import_module(self):
        """モジュールがインポートできること。"""
        from pr2m_export.providers import github_enterprise  # noqa: F401

    def test_inherits_github_provider(self):
        """GitHubProvider を継承していること。"""
        assert issubclass(GitHubEnterpriseProvider, GitHubProvider)

    def test_inherits_base_provider(self):
        """BaseProvider を継承していること（GitHubProvider 経由）。"""
        assert issubclass(GitHubEnterpriseProvider, BaseProvider)


class TestGitHubEnterpriseProviderInstantiation:
    """GitHubEnterpriseProvider のインスタンス化テスト。"""

    def test_instantiate_with_required_args(self):
        """必須引数でインスタンス化できること。"""
        client = MagicMock()
        provider = GitHubEnterpriseProvider(
            http_client=client,
            base_url="https://github.example.com/api/v3",
            repo="owner/repo",
        )
        assert provider._http_client is client
        assert provider._base_url == "https://github.example.com/api/v3"
        assert provider._repo == "owner/repo"
        assert provider._state == "merged"
        assert provider._pr_ids is None

    def test_instantiate_with_all_args(self):
        """全引数でインスタンス化できること。"""
        client = MagicMock()
        provider = GitHubEnterpriseProvider(
            http_client=client,
            base_url="https://ghe.corp.com/api/v3/",
            repo="my-org/my-repo",
            state="open",
            pr_ids=[1, 2, 3],
        )
        assert provider._base_url == "https://ghe.corp.com/api/v3"
        assert provider._repo == "my-org/my-repo"
        assert provider._state == "open"
        assert provider._pr_ids == [1, 2, 3]

    def test_base_url_trailing_slash_stripped(self):
        """base_url の末尾スラッシュが除去されること。"""
        client = MagicMock()
        provider = GitHubEnterpriseProvider(
            http_client=client,
            base_url="https://github.example.com/api/v3///",
            repo="o/r",
        )
        assert provider._base_url == "https://github.example.com/api/v3"

    def test_state_lowercased(self):
        """state が小文字に変換されること。"""
        client = MagicMock()
        provider = GitHubEnterpriseProvider(
            http_client=client,
            base_url="https://github.example.com/api/v3",
            repo="o/r",
            state="MERGED",
        )
        assert provider._state == "merged"


class TestGitHubEnterpriseProviderValidateRepo:
    """_validate_repo メソッドのテスト。"""

    def test_valid_repo(self):
        """正常な {owner}/{repo} 形式が受け入れられること。"""
        client = MagicMock()
        provider = GitHubEnterpriseProvider(
            http_client=client,
            base_url="https://github.example.com/api/v3",
            repo="owner/repo",
        )
        assert provider._repo == "owner/repo"

    def test_valid_repo_with_leading_trailing_slashes(self):
        """前後のスラッシュが除去されて正規化されること。"""
        client = MagicMock()
        provider = GitHubEnterpriseProvider(
            http_client=client,
            base_url="https://github.example.com/api/v3",
            repo="/owner/repo/",
        )
        assert provider._repo == "owner/repo"

    def test_invalid_repo_no_slash(self):
        """スラッシュなしの場合 SystemExit が発生すること。"""
        client = MagicMock()
        with pytest.raises(SystemExit):
            GitHubEnterpriseProvider(
                http_client=client,
                base_url="https://github.example.com/api/v3",
                repo="noslash",
            )

    def test_invalid_repo_too_many_parts(self):
        """3セグメント以上の場合 SystemExit が発生すること。"""
        client = MagicMock()
        with pytest.raises(SystemExit):
            GitHubEnterpriseProvider(
                http_client=client,
                base_url="https://github.example.com/api/v3",
                repo="a/b/c",
            )

    def test_invalid_repo_empty_owner(self):
        """owner が空の場合 SystemExit が発生すること。"""
        client = MagicMock()
        with pytest.raises(SystemExit):
            GitHubEnterpriseProvider(
                http_client=client,
                base_url="https://github.example.com/api/v3",
                repo="/repo",
            )

    def test_invalid_repo_empty_repo_name(self):
        """repo名が空の場合 SystemExit が発生すること。"""
        client = MagicMock()
        with pytest.raises(SystemExit):
            GitHubEnterpriseProvider(
                http_client=client,
                base_url="https://github.example.com/api/v3",
                repo="owner/",
            )

    def test_invalid_repo_only_slashes(self):
        """スラッシュのみの場合 SystemExit が発生すること。"""
        client = MagicMock()
        with pytest.raises(SystemExit):
            GitHubEnterpriseProvider(
                http_client=client,
                base_url="https://github.example.com/api/v3",
                repo="///",
            )


class TestGitHubEnterpriseProviderInheritedMethods:
    """親クラスから継承したメソッドの存在確認テスト。"""

    def _make_provider(self):
        """テスト用プロバイダインスタンスを生成する。"""
        client = MagicMock()
        return GitHubEnterpriseProvider(
            http_client=client,
            base_url="https://github.example.com/api/v3",
            repo="o/r",
        )

    def test_list_pull_requests_exists_and_callable(self):
        """list_pull_requests が callable であること。"""
        provider = self._make_provider()
        assert callable(provider.list_pull_requests)

    def test_get_pull_request_detail_exists_and_callable(self):
        """get_pull_request_detail が callable であること。"""
        provider = self._make_provider()
        assert callable(provider.get_pull_request_detail)

    def test_get_comments_exists_and_callable(self):
        """get_comments が callable であること。"""
        provider = self._make_provider()
        assert callable(provider.get_comments)

    def test_get_review_comments_exists_and_callable(self):
        """get_review_comments が callable であること。"""
        provider = self._make_provider()
        assert callable(provider.get_review_comments)

    def test_get_diff_exists_and_callable(self):
        """get_diff が callable であること。"""
        provider = self._make_provider()
        assert callable(provider.get_diff)


class TestGitHubEnterpriseProviderBaseUrl:
    """base_url の使用とエンドポイントURL構築のテスト。"""

    def _make_provider(self, base_url="https://github.example.com/api/v3"):
        """テスト用プロバイダインスタンスを生成する。"""
        client = MagicMock()
        return GitHubEnterpriseProvider(
            http_client=client,
            base_url=base_url,
            repo="owner/repo",
        )

    def test_base_url_not_replaced_with_api_github_com(self):
        """base_url が api.github.com に置き換えられないこと。"""
        provider = self._make_provider(
            base_url="https://ghe.corp.example.com/api/v3"
        )
        assert (
            provider._base_url
            == "https://ghe.corp.example.com/api/v3"
        )
        assert "api.github.com" not in provider._base_url

    def test_endpoint_url_uses_base_url(self):
        """エンドポイントURLに base_url が使用されること。"""
        provider = self._make_provider(
            base_url="https://ghe.corp.example.com/api/v3"
        )
        provider._http_client.get.return_value = {
            "number": 1,
            "title": "Test",
            "body": "",
            "state": "open",
            "merged_at": None,
            "user": {"login": "user"},
            "created_at": "2024-01-01T00:00:00Z",
        }

        provider.get_pull_request_detail(1)

        provider._http_client.get.assert_called_once_with(
            "https://ghe.corp.example.com/api/v3/repos/owner/repo/pulls/1"
        )

    def test_endpoint_url_no_double_slashes(self):
        """エンドポイントURLにダブルスラッシュが含まれないこと。"""
        provider = self._make_provider(
            base_url="https://ghe.corp.example.com/api/v3/"
        )
        provider._http_client.get.return_value = {
            "number": 42,
            "title": "Test",
            "body": "",
            "state": "open",
            "merged_at": None,
            "user": {"login": "user"},
            "created_at": "2024-01-01T00:00:00Z",
        }

        provider.get_pull_request_detail(42)

        called_url = provider._http_client.get.call_args[0][0]
        # https:// のダブルスラッシュは許容するが、パス部分にダブルスラッシュがないこと
        path_part = called_url.split("://", 1)[1]
        assert "//" not in path_part

    def test_get_diff_uses_base_url(self):
        """get_diff が base_url を使用してエンドポイントを構築すること。"""
        provider = self._make_provider(
            base_url="https://ghe.corp.example.com/api/v3"
        )
        provider._http_client.get_text.return_value = "diff content"

        provider.get_diff(10)

        call_args = provider._http_client.get_text.call_args
        assert call_args[0][0] == (
            "https://ghe.corp.example.com/api/v3/repos/owner/repo/pulls/10"
        )

    def test_get_comments_uses_base_url(self):
        """get_comments が base_url を使用してエンドポイントを構築すること。"""
        provider = self._make_provider(
            base_url="https://ghe.corp.example.com/api/v3"
        )
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = []
        response.headers = {"Link": ""}
        provider._http_client.get_response.return_value = response

        provider.get_comments(5)

        expected_url = (
            "https://ghe.corp.example.com/api/v3"
            "/repos/owner/repo/issues/5/comments"
        )
        provider._http_client.get_response.assert_called_once_with(
            expected_url,
            params={"per_page": 100},
        )
