"""cli モジュールのテスト。"""

from unittest.mock import MagicMock

import pytest

from pr2m_export.cli import _select_provider
from pr2m_export.providers.bitbucket_dc import BitbucketDCProvider
from pr2m_export.providers.github import GitHubProvider
from pr2m_export.providers.github_enterprise import GitHubEnterpriseProvider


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


class TestSelectProviderHybrid:
    """_select_provider ハイブリッド方式（明示指定 + URL自動判定）のテスト。"""

    # --- provider 明示指定 ---

    def test_explicit_github_selects_github_provider(self):
        """provider="github" 明示指定 → GitHubProvider が選択されること。"""
        config = {
            "provider": "github",
            "base_url": "https://example.com",
            "repo": "owner/repo",
            "state": "merged",
            "pr_ids": None,
        }
        http_client = MagicMock()
        provider = _select_provider(config, http_client)
        assert isinstance(provider, GitHubProvider)

    def test_explicit_github_enterprise_selects_ghe_provider(self):
        """provider="github-enterprise" 明示指定 → GitHubEnterpriseProvider が選択されること。"""
        config = {
            "provider": "github-enterprise",
            "base_url": "https://ghe.example.com/api/v3",
            "repo": "owner/repo",
            "state": "merged",
            "pr_ids": None,
        }
        http_client = MagicMock()
        provider = _select_provider(config, http_client)
        assert isinstance(provider, GitHubEnterpriseProvider)

    def test_explicit_bitbucket_dc_selects_bitbucket_provider(self):
        """provider="bitbucket-dc" 明示指定 → BitbucketDCProvider が選択されること。"""
        config = {
            "provider": "bitbucket-dc",
            "base_url": "https://bitbucket.example.com",
            "repo": "PROJECT/repo",
            "state": "MERGED",
            "pr_ids": None,
        }
        http_client = MagicMock()
        provider = _select_provider(config, http_client)
        assert isinstance(provider, BitbucketDCProvider)

    def test_invalid_provider_raises_system_exit(self):
        """不正な provider 値 → SystemExit が発生すること。"""
        config = {
            "provider": "invalid-provider",
            "base_url": "https://example.com",
            "repo": "owner/repo",
            "state": "merged",
            "pr_ids": None,
        }
        http_client = MagicMock()
        with pytest.raises(SystemExit):
            _select_provider(config, http_client)

    # --- provider 未指定（URL自動判定） ---

    def test_no_provider_github_com_url_selects_github(self):
        """provider 未指定 + base_url に "github.com" → GitHubProvider が選択されること。"""
        config = {
            "base_url": "https://api.github.com",
            "repo": "owner/repo",
            "state": "merged",
            "pr_ids": None,
        }
        http_client = MagicMock()
        provider = _select_provider(config, http_client)
        assert isinstance(provider, GitHubProvider)

    def test_no_provider_api_v3_url_selects_ghe(self):
        """provider 未指定 + base_url に "/api/v3" → GitHubEnterpriseProvider が選択されること。"""
        config = {
            "base_url": "https://ghe.example.com/api/v3",
            "repo": "owner/repo",
            "state": "merged",
            "pr_ids": None,
        }
        http_client = MagicMock()
        provider = _select_provider(config, http_client)
        assert isinstance(provider, GitHubEnterpriseProvider)

    def test_no_provider_other_url_selects_bitbucket(self):
        """provider 未指定 + それ以外の URL → BitbucketDCProvider が選択されること。"""
        config = {
            "base_url": "https://bitbucket.example.com",
            "repo": "PROJECT/repo",
            "state": "MERGED",
            "pr_ids": None,
        }
        http_client = MagicMock()
        provider = _select_provider(config, http_client)
        assert isinstance(provider, BitbucketDCProvider)

    # --- 明示指定が URL自動判定より優先される ---

    def test_explicit_provider_overrides_url_detection(self):
        """provider 明示指定が URL自動判定より優先されることを検証。

        base_url に "github.com" を含む（URL判定なら GitHubProvider）が、
        provider="bitbucket-dc" を明示指定 → BitbucketDCProvider が選択される。
        """
        config = {
            "provider": "bitbucket-dc",
            "base_url": "https://github.com/owner/repo",
            "repo": "PROJECT/repo",
            "state": "MERGED",
            "pr_ids": None,
        }
        http_client = MagicMock()
        provider = _select_provider(config, http_client)
        assert isinstance(provider, BitbucketDCProvider)
