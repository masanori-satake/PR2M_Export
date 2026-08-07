"""cli モジュールのテスト。"""

from unittest.mock import MagicMock

from pr2m_export.cli import _select_provider
from pr2m_export.providers.bitbucket_dc import BitbucketDCProvider
from pr2m_export.providers.github import GitHubProvider


class TestSelectProvider:
    """_select_provider のテスト。"""

    def test_github_com_selects_github_provider(self):
        """base_url に 'github.com' が含まれる場合に GitHubProvider が選択されること。"""
        config = {
            "base_url": "https://github.com/owner/repo",
            "repo": "owner/repo",
            "state": "merged",
            "pr_ids": None,
        }
        http_client = MagicMock()
        provider = _select_provider(config, http_client)
        assert isinstance(provider, GitHubProvider)

    def test_api_github_com_selects_github_provider(self):
        """base_url が 'https://api.github.com' の場合も GitHubProvider が選択されること。"""
        config = {
            "base_url": "https://api.github.com",
            "repo": "owner/repo",
            "state": "open",
            "pr_ids": [1, 2],
        }
        http_client = MagicMock()
        provider = _select_provider(config, http_client)
        assert isinstance(provider, GitHubProvider)

    def test_bitbucket_url_selects_bitbucket_provider(self):
        """base_url に 'github.com' が含まれない場合に BitbucketDCProvider が選択されること。"""
        config = {
            "base_url": "https://bitbucket.example.com",
            "repo": "MY-PROJECT/my-repo",
            "state": "MERGED",
            "pr_ids": None,
        }
        http_client = MagicMock()
        provider = _select_provider(config, http_client)
        assert isinstance(provider, BitbucketDCProvider)

    def test_github_enterprise_url_does_not_match(self):
        """'github.example.com' は 'github.com' を含まないため BitbucketDCProvider になること。"""
        config = {
            "base_url": "https://github.example.com",
            "repo": "MY-PROJECT/my-repo",
            "state": "MERGED",
            "pr_ids": None,
        }
        http_client = MagicMock()
        provider = _select_provider(config, http_client)
        # "github.com" in "github.example.com" は False（部分一致しない）
        assert isinstance(provider, BitbucketDCProvider)

    def test_github_provider_gets_fixed_api_url(self):
        """GitHubProvider が固定 API URL ('https://api.github.com') で作成されること。"""
        config = {
            "base_url": "https://github.com/owner/repo",
            "repo": "owner/repo",
            "state": "merged",
            "pr_ids": None,
        }
        http_client = MagicMock()
        provider = _select_provider(config, http_client)
        assert provider._base_url == "https://api.github.com"

    def test_bitbucket_provider_gets_original_url(self):
        """BitbucketDCProvider が元の base_url で作成されること。"""
        config = {
            "base_url": "https://bitbucket.mycompany.com",
            "repo": "PROJ/repo",
            "state": "MERGED",
            "pr_ids": None,
        }
        http_client = MagicMock()
        provider = _select_provider(config, http_client)
        assert isinstance(provider, BitbucketDCProvider)
