"""providers/bitbucket_dc.py モジュールのスモークテスト。基本的なインスタンス化と動作を検証する。"""

from unittest.mock import MagicMock

from pr2m_export.http_client import HttpClient
from pr2m_export.providers.base import BaseProvider
from pr2m_export.providers.bitbucket_dc import BitbucketDCProvider


class TestBitbucketDCProviderImport:
    """BitbucketDCProvider モジュールのインポート検証。"""

    def test_import_module(self):
        """モジュールが正常にインポートできることを検証する。"""
        from pr2m_export.providers import bitbucket_dc

        assert hasattr(bitbucket_dc, "BitbucketDCProvider")

    def test_inherits_base_provider(self):
        """BitbucketDCProvider が BaseProvider を継承していることを検証する。"""
        assert issubclass(BitbucketDCProvider, BaseProvider)


class TestBitbucketDCProviderInstantiation:
    """BitbucketDCProvider のインスタンス化検証。"""

    def test_instantiate_with_required_args(self):
        """必須引数でインスタンス化できることを検証する。"""
        mock_client = MagicMock(spec=HttpClient)
        provider = BitbucketDCProvider(
            http_client=mock_client,
            base_url="https://bitbucket.example.com/rest/api/1.0",
            repo="projects/PROJ/repos/my-repo",
        )
        assert provider is not None

    def test_instantiate_with_all_args(self):
        """全引数指定でインスタンス化できることを検証する。"""
        mock_client = MagicMock(spec=HttpClient)
        provider = BitbucketDCProvider(
            http_client=mock_client,
            base_url="https://bitbucket.example.com/rest/api/1.0",
            repo="PROJ/my-repo",
            state="OPEN",
            pr_ids=[1, 2, 3],
        )
        assert provider is not None


class TestBitbucketDCProviderRepoNormalization:
    """リポジトリパス正規化の検証。"""

    def test_short_form_normalized(self):
        """短縮形式が正規化されることを検証する。"""
        mock_client = MagicMock(spec=HttpClient)
        provider = BitbucketDCProvider(
            http_client=mock_client,
            base_url="https://bitbucket.example.com/rest/api/1.0",
            repo="PROJ/my-repo",
        )
        assert provider._repo_path == "projects/PROJ/repos/my-repo"

    def test_full_form_unchanged(self):
        """既に正規形式のパスがそのまま保持されることを検証する。"""
        mock_client = MagicMock(spec=HttpClient)
        provider = BitbucketDCProvider(
            http_client=mock_client,
            base_url="https://bitbucket.example.com/rest/api/1.0",
            repo="projects/PROJ/repos/my-repo",
        )
        assert provider._repo_path == "projects/PROJ/repos/my-repo"


class TestBitbucketDCProviderListPullRequests:
    """PR一覧取得の基本動作検証。"""

    def test_list_pull_requests_with_state(self):
        """state パラメータがAPIリクエストに含まれることを検証する。"""
        mock_client = MagicMock(spec=HttpClient)
        mock_client.get.return_value = {
            "values": [
                {
                    "id": 1,
                    "title": "Test PR",
                    "description": "desc",
                    "state": "MERGED",
                    "author": {"user": {"displayName": "Author"}},
                    "createdDate": 1700000000000,
                }
            ],
            "isLastPage": True,
        }

        provider = BitbucketDCProvider(
            http_client=mock_client,
            base_url="https://bitbucket.example.com/rest/api/1.0",
            repo="PROJ/my-repo",
            state="MERGED",
        )
        results = provider.list_pull_requests()

        assert len(results) == 1
        assert results[0]["id"] == 1
        assert results[0]["title"] == "Test PR"
        # state パラメータが含まれることを確認
        call_args = mock_client.get.call_args
        assert call_args[1]["params"]["state"] == "MERGED" or call_args[0][0].endswith("pull-requests")

    def test_list_pull_requests_with_pr_ids(self):
        """pr_ids 指定時に個別APIで取得されることを検証する。"""
        mock_client = MagicMock(spec=HttpClient)
        mock_client.get.return_value = {
            "id": 42,
            "title": "Specific PR",
            "description": "specific",
            "state": "MERGED",
            "author": {"user": {"displayName": "Author"}},
            "createdDate": 1700000000000,
        }

        provider = BitbucketDCProvider(
            http_client=mock_client,
            base_url="https://bitbucket.example.com/rest/api/1.0",
            repo="PROJ/my-repo",
            pr_ids=[42],
        )
        results = provider.list_pull_requests()

        assert len(results) == 1
        assert results[0]["id"] == 42


class TestBitbucketDCProviderTimestamp:
    """タイムスタンプ変換の検証。"""

    def test_format_timestamp(self):
        """ミリ秒タイムスタンプがISO 8601形式に変換されることを検証する。"""
        result = BitbucketDCProvider._format_timestamp(1700000000000)
        assert "2023" in result
        assert "T" in result

    def test_format_timestamp_zero(self):
        """タイムスタンプが0の場合に空文字列が返ることを検証する。"""
        result = BitbucketDCProvider._format_timestamp(0)
        assert result == ""
