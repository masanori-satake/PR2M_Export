"""CLI プロバイダ選択ロジックのプロパティテスト。"""

from unittest.mock import MagicMock

import pytest
from hypothesis import given
from hypothesis import strategies as st

from pr2m_export.cli import _detect_provider_by_url, _select_provider
from pr2m_export.providers.bitbucket_dc import BitbucketDCProvider
from pr2m_export.providers.github import GitHubProvider
from pr2m_export.providers.github_enterprise import GitHubEnterpriseProvider

_VALID_PROVIDERS = {"github", "github-enterprise", "bitbucket-dc"}


class TestProviderExplicitPriorityProperty:
    """provider 明示指定の優先性プロパティテスト。"""

    @given(
        provider_name=st.sampled_from(
            ["github", "github-enterprise", "bitbucket-dc"]
        ),
        base_url=st.text(min_size=1, max_size=200),
    )
    def test_explicit_provider_always_matches_name(
        self, provider_name, base_url
    ):
        """有効な provider 名が常に対応するクラスを返すこと。

        **Validates: Requirements 2.1, 2.2, 2.3, 2.5**
        """
        config = {
            "provider": provider_name,
            "base_url": base_url,
            "repo": "owner/repo",
            "state": "merged",
            "pr_ids": None,
        }
        http_client = MagicMock()
        provider = _select_provider(config, http_client)

        expected_types = {
            "github": GitHubProvider,
            "github-enterprise": GitHubEnterpriseProvider,
            "bitbucket-dc": BitbucketDCProvider,
        }
        assert type(provider) is expected_types[provider_name]


class TestUrlAutoDetectionProperty:
    """URL自動判定の網羅性と相互排他性プロパティテスト。"""

    @given(base_url=st.text(min_size=1, max_size=200))
    def test_always_returns_exactly_one_provider_type(self, base_url):
        """任意のURL文字列に対して正確に1つのプロバイダを選択すること。

        **Validates: Requirements 3.1, 3.2, 3.3, 7.1, 7.2**
        """
        config = {
            "base_url": base_url,
            "repo": "owner/repo",
            "state": "merged",
            "pr_ids": None,
        }
        http_client = MagicMock()
        provider = _detect_provider_by_url(base_url, config, http_client)

        # 正確に1つの型に一致する（GHE は GitHub を継承するため type() で厳密判定）
        types = [
            GitHubProvider,
            GitHubEnterpriseProvider,
            BitbucketDCProvider,
        ]
        matches = [type(provider) is t for t in types]
        assert sum(matches) == 1

    @given(base_url=st.text(min_size=1, max_size=200))
    def test_selection_consistent_with_rules(self, base_url):
        """選択結果がルールと一致すること。

        **Validates: Requirements 3.1, 3.2, 3.3, 7.1, 7.2**
        """
        config = {
            "base_url": base_url,
            "repo": "owner/repo",
            "state": "merged",
            "pr_ids": None,
        }
        http_client = MagicMock()
        provider = _detect_provider_by_url(base_url, config, http_client)

        if "github.com" in base_url:
            assert type(provider) is GitHubProvider
        elif "/api/v3" in base_url:
            assert type(provider) is GitHubEnterpriseProvider
        else:
            assert type(provider) is BitbucketDCProvider
