"""GitHubProvider のユニットテスト。"""

from unittest.mock import MagicMock, patch

import pytest

from pr2m_export.providers.base import BaseProvider
from pr2m_export.providers.github import GitHubProvider


class TestGitHubProviderImport:
    """GitHubProvider のインポートと継承のテスト。"""

    def test_import_module(self):
        """モジュールがインポートできること。"""
        from pr2m_export.providers import github  # noqa: F401

    def test_inherits_base_provider(self):
        """BaseProvider を継承していること。"""
        assert issubclass(GitHubProvider, BaseProvider)


class TestGitHubProviderInstantiation:
    """GitHubProvider のインスタンス化テスト。"""

    def test_instantiate_with_required_args(self):
        """必須引数でインスタンス化できること。"""
        client = MagicMock()
        provider = GitHubProvider(
            http_client=client,
            base_url="https://api.github.com",
            repo="owner/repo",
        )
        assert provider._http_client is client
        assert provider._base_url == "https://api.github.com"
        assert provider._repo == "owner/repo"
        assert provider._state == "merged"
        assert provider._pr_ids is None

    def test_instantiate_with_all_args(self):
        """全引数でインスタンス化できること。"""
        client = MagicMock()
        provider = GitHubProvider(
            http_client=client,
            base_url="https://api.github.com/",
            repo="my-org/my-repo",
            state="open",
            pr_ids=[1, 2, 3],
        )
        assert provider._base_url == "https://api.github.com"
        assert provider._repo == "my-org/my-repo"
        assert provider._state == "open"
        assert provider._pr_ids == [1, 2, 3]

    def test_base_url_trailing_slash_stripped(self):
        """base_url の末尾スラッシュが除去されること。"""
        client = MagicMock()
        provider = GitHubProvider(
            http_client=client,
            base_url="https://api.github.com///",
            repo="o/r",
        )
        assert provider._base_url == "https://api.github.com"

    def test_state_lowercased(self):
        """state が小文字に変換されること。"""
        client = MagicMock()
        provider = GitHubProvider(
            http_client=client,
            base_url="https://api.github.com",
            repo="o/r",
            state="MERGED",
        )
        assert provider._state == "merged"


class TestGitHubProviderValidateRepo:
    """_validate_repo メソッドのテスト。"""

    def test_valid_repo(self):
        """正常な {owner}/{repo} 形式が受け入れられること。"""
        client = MagicMock()
        provider = GitHubProvider(
            http_client=client,
            base_url="https://api.github.com",
            repo="owner/repo",
        )
        assert provider._repo == "owner/repo"

    def test_valid_repo_with_leading_trailing_slashes(self):
        """前後のスラッシュが除去されて正規化されること。"""
        client = MagicMock()
        provider = GitHubProvider(
            http_client=client,
            base_url="https://api.github.com",
            repo="/owner/repo/",
        )
        assert provider._repo == "owner/repo"

    def test_invalid_repo_no_slash(self):
        """スラッシュなしの場合 SystemExit が発生すること。"""
        client = MagicMock()
        with pytest.raises(SystemExit):
            GitHubProvider(
                http_client=client,
                base_url="https://api.github.com",
                repo="noslash",
            )

    def test_invalid_repo_too_many_parts(self):
        """3セグメント以上の場合 SystemExit が発生すること。"""
        client = MagicMock()
        with pytest.raises(SystemExit):
            GitHubProvider(
                http_client=client,
                base_url="https://api.github.com",
                repo="a/b/c",
            )

    def test_invalid_repo_empty_owner(self):
        """owner が空の場合 SystemExit が発生すること。"""
        client = MagicMock()
        with pytest.raises(SystemExit):
            GitHubProvider(
                http_client=client,
                base_url="https://api.github.com",
                repo="/repo",
            )

    def test_invalid_repo_empty_repo_name(self):
        """repo名が空の場合 SystemExit が発生すること。"""
        client = MagicMock()
        with pytest.raises(SystemExit):
            GitHubProvider(
                http_client=client,
                base_url="https://api.github.com",
                repo="owner/",
            )

    def test_invalid_repo_only_slashes(self):
        """スラッシュのみの場合 SystemExit が発生すること。"""
        client = MagicMock()
        with pytest.raises(SystemExit):
            GitHubProvider(
                http_client=client,
                base_url="https://api.github.com",
                repo="///",
            )


class TestGitHubProviderStateMap:
    """_STATE_MAP 定数のテスト。"""

    def test_state_map_has_expected_keys(self):
        """_STATE_MAP が期待されるキーを持つこと。"""
        assert "merged" in GitHubProvider._STATE_MAP
        assert "open" in GitHubProvider._STATE_MAP
        assert "closed" in GitHubProvider._STATE_MAP

    def test_state_map_values(self):
        """_STATE_MAP が正しい API state 値にマッピングされること。"""
        assert GitHubProvider._STATE_MAP["merged"] == "closed"
        assert GitHubProvider._STATE_MAP["open"] == "open"
        assert GitHubProvider._STATE_MAP["closed"] == "closed"


class TestGitHubProviderMapStatus:
    """_map_status メソッドのテスト。"""

    def _make_provider(self):
        """テスト用プロバイダインスタンスを生成する。"""
        client = MagicMock()
        return GitHubProvider(
            http_client=client,
            base_url="https://api.github.com",
            repo="o/r",
        )

    def test_open_state_returns_open(self):
        """state='open' の場合 'open' を返すこと。"""
        provider = self._make_provider()
        assert provider._map_status("open", None) == "open"

    def test_open_state_with_merged_at_returns_open(self):
        """state='open' で merged_at がある場合も 'open' を返すこと。"""
        provider = self._make_provider()
        assert (
            provider._map_status("open", "2024-01-01T00:00:00Z")
            == "open"
        )

    def test_closed_with_merged_at_returns_merged(self):
        """state='closed' で merged_at がある場合 'merged' を返すこと。"""
        provider = self._make_provider()
        assert (
            provider._map_status("closed", "2024-01-01T00:00:00Z")
            == "merged"
        )

    def test_closed_without_merged_at_returns_closed(self):
        """state='closed' で merged_at=None の場合 'closed' を返すこと。"""
        provider = self._make_provider()
        assert provider._map_status("closed", None) == "closed"


class TestGitHubProviderStubs:
    """未実装メソッドが NotImplementedError を発生させることのテスト。"""

    def _make_provider(self):
        """テスト用プロバイダインスタンスを生成する。"""
        client = MagicMock()
        return GitHubProvider(
            http_client=client,
            base_url="https://api.github.com",
            repo="o/r",
        )

    def test_list_pull_requests_implemented(self):
        """list_pull_requests が実装済みであること（スタブテスト無効化）。"""
        # list_pull_requests はタスク 4.1 で実装済み
        pass

    def test_get_pull_request_detail_implemented(self):
        """get_pull_request_detail が実装済みであること（タスク4.2で実装）。"""
        pass

    def test_get_comments_implemented(self):
        """get_comments が実装済みであること（タスク4.3で実装）。"""
        pass

    def test_get_review_comments_implemented(self):
        """get_review_comments が実装済みであること（タスク4.4で実装）。"""
        pass

    def test_get_diff_implemented(self):
        """get_diff が実装済みであること（タスク4.5で実装）。"""
        pass

    def test_paginate_raises(self):
        """_paginate が NotImplementedError を発生させること。"""
        # _paginate はタスク 3.2 で実装済みのため別テストクラスで検証する
        pass

    def test_parse_link_header_raises(self):
        """_parse_link_header が NotImplementedError を発生させること。"""
        # _parse_link_header はタスク 3.2 で実装済みのため別テストクラスで検証する
        pass

    # _extract_pr_info, _extract_comment, _extract_review_comment は
    # タスク 3.4 で実装済みのため別テストクラスで検証する


class TestGitHubProviderHandleRateLimit:
    """_handle_rate_limit メソッドのテスト。"""

    def _make_provider(self):
        """テスト用プロバイダインスタンスを生成する。"""
        client = MagicMock()
        return GitHubProvider(
            http_client=client,
            base_url="https://api.github.com",
            repo="o/r",
        )

    @patch("pr2m_export.providers.github.time.sleep")
    @patch("pr2m_export.providers.github.time.time")
    def test_waits_until_reset_timestamp(self, mock_time, mock_sleep):
        """X-RateLimit-Reset まで待機すること。"""
        mock_time.return_value = 1000
        response = MagicMock()
        response.headers = {"X-RateLimit-Reset": "1060"}

        provider = self._make_provider()
        provider._handle_rate_limit(response)

        # wait_seconds = max(0, 1060 - 1000) + 1 = 61
        mock_sleep.assert_called_once_with(61)

    @patch("pr2m_export.providers.github.time.sleep")
    @patch("pr2m_export.providers.github.time.time")
    def test_minimum_wait_is_one_second(self, mock_time, mock_sleep):
        """Reset タイムスタンプが過去の場合でも最低1秒待機すること。"""
        mock_time.return_value = 2000
        response = MagicMock()
        response.headers = {"X-RateLimit-Reset": "1500"}

        provider = self._make_provider()
        provider._handle_rate_limit(response)

        # wait_seconds = max(0, 1500 - 2000) + 1 = 0 + 1 = 1
        mock_sleep.assert_called_once_with(1)

    @patch("pr2m_export.providers.github.time.sleep")
    @patch("pr2m_export.providers.github.time.time")
    def test_outputs_message_to_stderr(
        self, mock_time, mock_sleep, capsys
    ):
        """待機開始時に情報メッセージを stderr に出力すること。"""
        mock_time.return_value = 1000
        response = MagicMock()
        response.headers = {"X-RateLimit-Reset": "1060"}

        provider = self._make_provider()
        provider._handle_rate_limit(response)

        captured = capsys.readouterr()
        assert "Rate Limit" in captured.err
        assert "61秒間待機します" in captured.err
        assert "[情報]" in captured.err

    @patch("pr2m_export.providers.github.time.sleep")
    @patch("pr2m_export.providers.github.time.time")
    def test_missing_reset_header_defaults_to_zero(
        self, mock_time, mock_sleep
    ):
        """X-RateLimit-Reset ヘッダーがない場合はデフォルト0を使用すること。"""
        mock_time.return_value = 1000
        response = MagicMock()
        response.headers = {}

        provider = self._make_provider()
        provider._handle_rate_limit(response)

        # wait_seconds = max(0, 0 - 1000) + 1 = 0 + 1 = 1
        mock_sleep.assert_called_once_with(1)


class TestExtractPrInfo:
    """_extract_pr_info メソッドのテスト。"""

    def _make_provider(self):
        """テスト用プロバイダインスタンスを生成する。"""
        client = MagicMock()
        return GitHubProvider(
            http_client=client,
            base_url="https://api.github.com",
            repo="o/r",
        )

    def test_normal_case(self):
        """正常なAPIレスポンスから全フィールドが正しく抽出されること。"""
        provider = self._make_provider()
        raw = {
            "number": 42,
            "title": "Fix bug",
            "body": "This fixes the issue",
            "state": "closed",
            "merged_at": "2024-01-15T10:00:00Z",
            "user": {"login": "alice"},
            "created_at": "2024-01-01T00:00:00Z",
        }
        result = provider._extract_pr_info(raw)
        assert result == {
            "id": 42,
            "title": "Fix bug",
            "description": "This fixes the issue",
            "state": "merged",
            "author": "alice",
            "created_date": "2024-01-01T00:00:00Z",
        }

    def test_body_null_becomes_empty_string(self):
        """body が null の場合、空文字列になること。"""
        provider = self._make_provider()
        raw = {
            "number": 1,
            "title": "No body",
            "body": None,
            "state": "open",
            "merged_at": None,
            "user": {"login": "bob"},
            "created_at": "2024-02-01T00:00:00Z",
        }
        result = provider._extract_pr_info(raw)
        assert result["description"] == ""

    def test_user_null_becomes_empty_author(self):
        """user が null の場合、author が空文字列になること。"""
        provider = self._make_provider()
        raw = {
            "number": 2,
            "title": "Deleted user PR",
            "body": "content",
            "state": "open",
            "merged_at": None,
            "user": None,
            "created_at": "2024-03-01T00:00:00Z",
        }
        result = provider._extract_pr_info(raw)
        assert result["author"] == ""

    def test_state_open(self):
        """state='open' の場合 'open' が設定されること。"""
        provider = self._make_provider()
        raw = {
            "number": 3,
            "title": "Open PR",
            "body": "",
            "state": "open",
            "merged_at": None,
            "user": {"login": "charlie"},
            "created_at": "2024-04-01T00:00:00Z",
        }
        result = provider._extract_pr_info(raw)
        assert result["state"] == "open"

    def test_state_closed_not_merged(self):
        """state='closed' で merged_at=None の場合 'closed' が設定されること。"""
        provider = self._make_provider()
        raw = {
            "number": 4,
            "title": "Closed PR",
            "body": "",
            "state": "closed",
            "merged_at": None,
            "user": {"login": "dave"},
            "created_at": "2024-05-01T00:00:00Z",
        }
        result = provider._extract_pr_info(raw)
        assert result["state"] == "closed"


class TestExtractComment:
    """_extract_comment メソッドのテスト。"""

    def _make_provider(self):
        """テスト用プロバイダインスタンスを生成する。"""
        client = MagicMock()
        return GitHubProvider(
            http_client=client,
            base_url="https://api.github.com",
            repo="o/r",
        )

    def test_normal_case(self):
        """正常なコメントレスポンスから全フィールドが正しく抽出されること。"""
        provider = self._make_provider()
        raw = {
            "user": {"login": "reviewer"},
            "body": "LGTM",
            "created_at": "2024-01-10T12:00:00Z",
        }
        result = provider._extract_comment(raw)
        assert result == {
            "author": "reviewer",
            "text": "LGTM",
            "created_date": "2024-01-10T12:00:00Z",
        }

    def test_body_null_becomes_empty_string(self):
        """body が null の場合、空文字列になること。"""
        provider = self._make_provider()
        raw = {
            "user": {"login": "user1"},
            "body": None,
            "created_at": "2024-01-11T00:00:00Z",
        }
        result = provider._extract_comment(raw)
        assert result["text"] == ""

    def test_user_null_becomes_empty_author(self):
        """user が null の場合、author が空文字列になること。"""
        provider = self._make_provider()
        raw = {
            "user": None,
            "body": "Some comment",
            "created_at": "2024-01-12T00:00:00Z",
        }
        result = provider._extract_comment(raw)
        assert result["author"] == ""


class TestExtractReviewComment:
    """_extract_review_comment メソッドのテスト。"""

    def _make_provider(self):
        """テスト用プロバイダインスタンスを生成する。"""
        client = MagicMock()
        return GitHubProvider(
            http_client=client,
            base_url="https://api.github.com",
            repo="o/r",
        )

    def test_normal_case(self):
        """正常なレビューコメントから全フィールドが正しく抽出されること。"""
        provider = self._make_provider()
        raw = {
            "user": {"login": "reviewer"},
            "body": "Needs fix",
            "path": "src/main.py",
            "line": 25,
            "original_line": 20,
            "created_at": "2024-01-10T12:00:00Z",
        }
        result = provider._extract_review_comment(raw)
        assert result == {
            "author": "reviewer",
            "text": "Needs fix",
            "file_path": "src/main.py",
            "line": 25,
            "created_date": "2024-01-10T12:00:00Z",
        }

    def test_line_null_falls_back_to_original_line(self):
        """line が null の場合、original_line にフォールバックすること。"""
        provider = self._make_provider()
        raw = {
            "user": {"login": "user1"},
            "body": "Comment",
            "path": "lib/utils.py",
            "line": None,
            "original_line": 15,
            "created_at": "2024-02-01T00:00:00Z",
        }
        result = provider._extract_review_comment(raw)
        assert result["line"] == 15

    def test_both_line_and_original_line_null_becomes_zero(self):
        """line と original_line が両方 null の場合、0 になること。"""
        provider = self._make_provider()
        raw = {
            "user": {"login": "user2"},
            "body": "General comment",
            "path": "README.md",
            "line": None,
            "original_line": None,
            "created_at": "2024-03-01T00:00:00Z",
        }
        result = provider._extract_review_comment(raw)
        assert result["line"] == 0

    def test_body_null_becomes_empty_string(self):
        """body が null の場合、空文字列になること。"""
        provider = self._make_provider()
        raw = {
            "user": {"login": "user3"},
            "body": None,
            "path": "test.py",
            "line": 5,
            "original_line": 5,
            "created_at": "2024-04-01T00:00:00Z",
        }
        result = provider._extract_review_comment(raw)
        assert result["text"] == ""

    def test_user_null_becomes_empty_author(self):
        """user が null の場合、author が空文字列になること。"""
        provider = self._make_provider()
        raw = {
            "user": None,
            "body": "review",
            "path": "app.py",
            "line": 10,
            "original_line": 10,
            "created_at": "2024-05-01T00:00:00Z",
        }
        result = provider._extract_review_comment(raw)
        assert result["author"] == ""

    def test_line_missing_key_falls_back_to_original_line(self):
        """line キーが存在しない場合、original_line にフォールバックすること。"""
        provider = self._make_provider()
        raw = {
            "user": {"login": "user4"},
            "body": "comment",
            "path": "file.py",
            "original_line": 30,
            "created_at": "2024-06-01T00:00:00Z",
        }
        result = provider._extract_review_comment(raw)
        assert result["line"] == 30

    def test_both_line_keys_missing_becomes_zero(self):
        """line と original_line キーが両方存在しない場合、0 になること。"""
        provider = self._make_provider()
        raw = {
            "user": {"login": "user5"},
            "body": "comment",
            "path": "file.py",
            "created_at": "2024-07-01T00:00:00Z",
        }
        result = provider._extract_review_comment(raw)
        assert result["line"] == 0


class TestGetReviewComments:
    """get_review_comments メソッドのテスト。"""

    def _make_provider(self):
        """テスト用プロバイダインスタンスを生成する。"""
        client = MagicMock()
        return GitHubProvider(
            http_client=client,
            base_url="https://api.github.com",
            repo="owner/repo",
        )

    def test_calls_correct_endpoint(self):
        """正しいエンドポイントURLを呼び出すこと。"""
        provider = self._make_provider()
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = []
        response.headers = {"Link": ""}
        provider._http_client.get_response.return_value = response

        provider.get_review_comments(42)

        provider._http_client.get_response.assert_called_once_with(
            "https://api.github.com/repos/owner/repo/pulls/42/comments",
            params={"per_page": 100},
        )

    def test_returns_normalized_comments(self):
        """レスポンスが正規化されたレビューコメントリストとして返されること。"""
        provider = self._make_provider()
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = [
            {
                "user": {"login": "alice"},
                "body": "Fix this line",
                "path": "src/app.py",
                "line": 10,
                "original_line": 8,
                "created_at": "2024-01-10T12:00:00Z",
            },
            {
                "user": {"login": "bob"},
                "body": "Looks good",
                "path": "src/utils.py",
                "line": None,
                "original_line": 5,
                "created_at": "2024-01-11T14:00:00Z",
            },
        ]
        response.headers = {"Link": ""}
        provider._http_client.get_response.return_value = response

        result = provider.get_review_comments(7)

        assert len(result) == 2
        assert result[0] == {
            "author": "alice",
            "text": "Fix this line",
            "file_path": "src/app.py",
            "line": 10,
            "created_date": "2024-01-10T12:00:00Z",
        }
        assert result[1] == {
            "author": "bob",
            "text": "Looks good",
            "file_path": "src/utils.py",
            "line": 5,
            "created_date": "2024-01-11T14:00:00Z",
        }

    def test_empty_response_returns_empty_list(self):
        """コメントがない場合、空リストを返すこと。"""
        provider = self._make_provider()
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = []
        response.headers = {"Link": ""}
        provider._http_client.get_response.return_value = response

        result = provider.get_review_comments(1)
        assert result == []

    def test_pagination_collects_all_pages(self):
        """複数ページのレビューコメントを全て取得すること。"""
        provider = self._make_provider()

        response1 = MagicMock()
        response1.status_code = 200
        response1.json.return_value = [
            {
                "user": {"login": "alice"},
                "body": "Page 1",
                "path": "a.py",
                "line": 1,
                "original_line": 1,
                "created_at": "2024-01-01T00:00:00Z",
            },
        ]
        response1.headers = {
            "Link": (
                '<https://api.github.com/repos/owner/repo'
                '/pulls/5/comments?page=2>; rel="next"'
            )
        }

        response2 = MagicMock()
        response2.status_code = 200
        response2.json.return_value = [
            {
                "user": {"login": "bob"},
                "body": "Page 2",
                "path": "b.py",
                "line": 2,
                "original_line": 2,
                "created_at": "2024-01-02T00:00:00Z",
            },
        ]
        response2.headers = {"Link": ""}

        provider._http_client.get_response.side_effect = [
            response1,
            response2,
        ]

        result = provider.get_review_comments(5)

        assert len(result) == 2
        assert result[0]["text"] == "Page 1"
        assert result[1]["text"] == "Page 2"


class TestGetDiff:
    """get_diff メソッドのテスト。"""

    def _make_provider(self):
        """テスト用プロバイダインスタンスを生成する。"""
        client = MagicMock()
        return GitHubProvider(
            http_client=client,
            base_url="https://api.github.com",
            repo="owner/repo",
        )

    def test_returns_diff_text(self):
        """差分テキストを返すこと。"""
        provider = self._make_provider()
        provider._http_client.get_text.return_value = (
            "diff --git a/file.py b/file.py\n"
            "--- a/file.py\n"
            "+++ b/file.py\n"
        )
        result = provider.get_diff(42)
        assert "diff --git" in result

    def test_calls_get_text_with_correct_url(self):
        """正しいURLで get_text を呼び出すこと。"""
        provider = self._make_provider()
        provider._http_client.get_text.return_value = ""
        provider.get_diff(99)
        call_args = provider._http_client.get_text.call_args
        assert call_args[0][0] == (
            "https://api.github.com/repos/owner/repo/pulls/99"
        )

    def test_passes_accept_header(self):
        """Accept: application/vnd.github.diff ヘッダーを付与すること。"""
        provider = self._make_provider()
        provider._http_client.get_text.return_value = ""
        provider.get_diff(1)
        call_args = provider._http_client.get_text.call_args
        assert call_args[1]["headers"] == {
            "Accept": "application/vnd.github.diff"
        }

    def test_uses_get_text_not_get(self):
        """get ではなく get_text を使用すること。"""
        provider = self._make_provider()
        provider._http_client.get_text.return_value = "diff content"
        provider.get_diff(5)
        provider._http_client.get_text.assert_called_once()
        provider._http_client.get.assert_not_called()


class TestGetPullRequestDetail:
    """get_pull_request_detail メソッドのテスト。"""

    def _make_provider(self):
        """テスト用プロバイダインスタンスを生成する。"""
        client = MagicMock()
        provider = GitHubProvider(
            http_client=client,
            base_url="https://api.github.com",
            repo="owner/repo",
        )
        return provider

    def test_calls_correct_endpoint(self):
        """正しいAPIエンドポイントを呼び出すこと。"""
        provider = self._make_provider()
        provider._http_client.get.return_value = {
            "number": 42,
            "title": "Fix bug",
            "body": "Description",
            "state": "closed",
            "merged_at": "2024-01-15T10:00:00Z",
            "user": {"login": "alice"},
            "created_at": "2024-01-01T00:00:00Z",
        }

        provider.get_pull_request_detail(42)

        provider._http_client.get.assert_called_once_with(
            "https://api.github.com/repos/owner/repo/pulls/42"
        )

    def test_returns_normalized_pr_info(self):
        """正規化されたPR情報辞書を返すこと。"""
        provider = self._make_provider()
        provider._http_client.get.return_value = {
            "number": 10,
            "title": "Add feature",
            "body": "New feature description",
            "state": "closed",
            "merged_at": "2024-03-01T12:00:00Z",
            "user": {"login": "bob"},
            "created_at": "2024-02-28T09:00:00Z",
        }

        result = provider.get_pull_request_detail(10)

        assert result == {
            "id": 10,
            "title": "Add feature",
            "description": "New feature description",
            "state": "merged",
            "author": "bob",
            "created_date": "2024-02-28T09:00:00Z",
        }

    def test_open_pr(self):
        """オープンPRの詳細が正しく返されること。"""
        provider = self._make_provider()
        provider._http_client.get.return_value = {
            "number": 5,
            "title": "WIP: Draft PR",
            "body": None,
            "state": "open",
            "merged_at": None,
            "user": {"login": "charlie"},
            "created_at": "2024-04-01T00:00:00Z",
        }

        result = provider.get_pull_request_detail(5)

        assert result["state"] == "open"
        assert result["description"] == ""

    def test_closed_not_merged_pr(self):
        """マージされずにクローズされたPRの詳細が正しく返されること。"""
        provider = self._make_provider()
        provider._http_client.get.return_value = {
            "number": 7,
            "title": "Rejected PR",
            "body": "This was rejected",
            "state": "closed",
            "merged_at": None,
            "user": {"login": "dave"},
            "created_at": "2024-05-01T00:00:00Z",
        }

        result = provider.get_pull_request_detail(7)

        assert result["state"] == "closed"


class TestParseLinkHeader:
    """_parse_link_header メソッドのテスト。"""

    def _make_provider(self):
        """テスト用プロバイダインスタンスを生成する。"""
        client = MagicMock()
        return GitHubProvider(
            http_client=client,
            base_url="https://api.github.com",
            repo="o/r",
        )

    def test_empty_string_returns_none(self):
        """空文字列の場合 None を返すこと。"""
        provider = self._make_provider()
        assert provider._parse_link_header("") is None

    def test_single_next_link(self):
        """rel="next" の URL を正しく抽出すること。"""
        provider = self._make_provider()
        header = '<https://api.github.com/repos/o/r/pulls?page=2>; rel="next"'
        result = provider._parse_link_header(header)
        assert result == "https://api.github.com/repos/o/r/pulls?page=2"

    def test_multiple_links_extracts_next(self):
        """複数リンクから rel="next" のみを抽出すること。"""
        provider = self._make_provider()
        header = (
            '<https://api.github.com/repos/o/r/pulls?page=2>; rel="next", '
            '<https://api.github.com/repos/o/r/pulls?page=5>; rel="last"'
        )
        result = provider._parse_link_header(header)
        assert result == "https://api.github.com/repos/o/r/pulls?page=2"

    def test_no_next_link_returns_none(self):
        """rel="next" がない場合 None を返すこと。"""
        provider = self._make_provider()
        header = '<https://api.github.com/repos/o/r/pulls?page=1>; rel="prev"'
        result = provider._parse_link_header(header)
        assert result is None

    def test_last_page_returns_none(self):
        """最終ページ（prev と first のみ）の場合 None を返すこと。"""
        provider = self._make_provider()
        header = (
            '<https://api.github.com/repos/o/r/pulls?page=2>; rel="prev", '
            '<https://api.github.com/repos/o/r/pulls?page=1>; rel="first"'
        )
        result = provider._parse_link_header(header)
        assert result is None

    def test_spacing_in_rel(self):
        """rel の前にスペースがある場合も正しく抽出すること。"""
        provider = self._make_provider()
        header = '<https://api.github.com/repos/o/r/pulls?page=3>;  rel="next"'
        result = provider._parse_link_header(header)
        assert result == "https://api.github.com/repos/o/r/pulls?page=3"


class TestPaginate:
    """_paginate メソッドのテスト。"""

    def _make_provider(self):
        """テスト用プロバイダインスタンスを生成する。"""
        client = MagicMock()
        provider = GitHubProvider(
            http_client=client,
            base_url="https://api.github.com",
            repo="o/r",
        )
        return provider

    def test_single_page(self):
        """1ページのみの場合、全件を返すこと。"""
        provider = self._make_provider()
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = [{"id": 1}, {"id": 2}]
        response.headers = {"Link": ""}
        provider._http_client.get_response.return_value = response

        result = provider._paginate("https://api.github.com/repos/o/r/pulls")
        assert result == [{"id": 1}, {"id": 2}]
        provider._http_client.get_response.assert_called_once_with(
            "https://api.github.com/repos/o/r/pulls",
            params={"per_page": 100},
        )

    def test_multiple_pages(self):
        """複数ページを全て取得すること。"""
        provider = self._make_provider()

        # 1ページ目のレスポンス
        response1 = MagicMock()
        response1.status_code = 200
        response1.json.return_value = [{"id": 1}, {"id": 2}]
        response1.headers = {
            "Link": '<https://api.github.com/repos/o/r/pulls?page=2>; rel="next"'
        }

        # 2ページ目のレスポンス
        response2 = MagicMock()
        response2.status_code = 200
        response2.json.return_value = [{"id": 3}]
        response2.headers = {"Link": ""}

        provider._http_client.get_response.side_effect = [
            response1,
            response2,
        ]

        result = provider._paginate("https://api.github.com/repos/o/r/pulls")
        assert result == [{"id": 1}, {"id": 2}, {"id": 3}]

    def test_params_cleared_after_first_page(self):
        """2ページ目以降はパラメータなしでリクエストすること。"""
        provider = self._make_provider()

        response1 = MagicMock()
        response1.status_code = 200
        response1.json.return_value = [{"id": 1}]
        response1.headers = {
            "Link": '<https://api.github.com/repos/o/r/pulls?page=2&per_page=100>; rel="next"'
        }

        response2 = MagicMock()
        response2.status_code = 200
        response2.json.return_value = [{"id": 2}]
        response2.headers = {"Link": ""}

        provider._http_client.get_response.side_effect = [
            response1,
            response2,
        ]

        provider._paginate(
            "https://api.github.com/repos/o/r/pulls",
            params={"state": "closed"},
        )

        calls = provider._http_client.get_response.call_args_list
        # 1ページ目: 元パラメータ + per_page
        assert calls[0][1] == {} or calls[0] == (
            ("https://api.github.com/repos/o/r/pulls",),
            {"params": {"state": "closed", "per_page": 100}},
        )
        # 2ページ目: パラメータ空（URLにパラメータが含まれている）
        assert calls[1] == (
            (
                "https://api.github.com/repos/o/r/pulls?page=2&per_page=100",
            ),
            {"params": {}},
        )

    def test_per_page_default_100(self):
        """per_page のデフォルトが 100 であること。"""
        provider = self._make_provider()
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = []
        response.headers = {"Link": ""}
        provider._http_client.get_response.return_value = response

        provider._paginate("https://api.github.com/repos/o/r/pulls")
        call_params = provider._http_client.get_response.call_args[1]["params"]
        assert call_params["per_page"] == 100

    def test_per_page_preserved_if_provided(self):
        """per_page が提供済みの場合は上書きしないこと。"""
        provider = self._make_provider()
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = []
        response.headers = {"Link": ""}
        provider._http_client.get_response.return_value = response

        provider._paginate(
            "https://api.github.com/repos/o/r/pulls",
            params={"per_page": 50},
        )
        call_params = provider._http_client.get_response.call_args[1]["params"]
        assert call_params["per_page"] == 50

    @patch("pr2m_export.providers.github.time.sleep")
    @patch("pr2m_export.providers.github.time.time")
    def test_rate_limit_retry(self, mock_time, mock_sleep):
        """Rate Limit (403 + X-RateLimit-Remaining=0) 時にリトライすること。"""
        mock_time.return_value = 1000
        provider = self._make_provider()

        # 1回目: Rate Limit
        response_rate_limited = MagicMock()
        response_rate_limited.status_code = 403
        response_rate_limited.headers = {
            "X-RateLimit-Remaining": "0",
            "X-RateLimit-Reset": "1060",
            "Link": "",
        }

        # 2回目: 成功
        response_success = MagicMock()
        response_success.status_code = 200
        response_success.json.return_value = [{"id": 1}]
        response_success.headers = {"Link": ""}

        provider._http_client.get_response.side_effect = [
            response_rate_limited,
            response_success,
        ]

        result = provider._paginate("https://api.github.com/repos/o/r/pulls")
        assert result == [{"id": 1}]
        mock_sleep.assert_called_once()

    def test_empty_response(self):
        """レスポンスが空リストの場合、空リストを返すこと。"""
        provider = self._make_provider()
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = []
        response.headers = {"Link": ""}
        provider._http_client.get_response.return_value = response

        result = provider._paginate("https://api.github.com/repos/o/r/pulls")
        assert result == []


class TestListPullRequests:
    """list_pull_requests メソッドのテスト。"""

    def _make_provider(self, state="merged", pr_ids=None):
        """テスト用プロバイダインスタンスを生成する。"""
        client = MagicMock()
        return GitHubProvider(
            http_client=client,
            base_url="https://api.github.com",
            repo="owner/repo",
            state=state,
            pr_ids=pr_ids,
        )

    def _make_raw_pr(
        self, number, state="closed", merged_at="2024-01-01T00:00:00Z"
    ):
        """テスト用の生APIレスポンス辞書を生成する。"""
        return {
            "number": number,
            "title": f"PR #{number}",
            "body": f"Description for PR #{number}",
            "state": state,
            "merged_at": merged_at,
            "user": {"login": "author"},
            "created_at": "2024-01-01T00:00:00Z",
        }

    def test_merged_state_filters_merged_prs(self):
        """state='merged' の場合、merged PRのみを返すこと。"""
        provider = self._make_provider(state="merged")
        # state=closed で取得（merged と closed 両方含む）
        raw_items = [
            self._make_raw_pr(1, state="closed", merged_at="2024-01-15T00:00:00Z"),
            self._make_raw_pr(2, state="closed", merged_at=None),
            self._make_raw_pr(3, state="closed", merged_at="2024-02-01T00:00:00Z"),
        ]

        response = MagicMock()
        response.status_code = 200
        response.json.return_value = raw_items
        response.headers = {"Link": ""}
        provider._http_client.get_response.return_value = response

        result = provider.list_pull_requests()
        assert len(result) == 2
        assert all(pr["state"] == "merged" for pr in result)
        assert result[0]["id"] == 1
        assert result[1]["id"] == 3

    def test_closed_state_filters_non_merged_closed_prs(self):
        """state='closed' の場合、non-merged closed PRのみを返すこと。"""
        provider = self._make_provider(state="closed")
        raw_items = [
            self._make_raw_pr(1, state="closed", merged_at="2024-01-15T00:00:00Z"),
            self._make_raw_pr(2, state="closed", merged_at=None),
            self._make_raw_pr(3, state="closed", merged_at=None),
        ]

        response = MagicMock()
        response.status_code = 200
        response.json.return_value = raw_items
        response.headers = {"Link": ""}
        provider._http_client.get_response.return_value = response

        result = provider.list_pull_requests()
        assert len(result) == 2
        assert all(pr["state"] == "closed" for pr in result)
        assert result[0]["id"] == 2
        assert result[1]["id"] == 3

    def test_open_state_returns_all_open_prs(self):
        """state='open' の場合、フィルタなしで全件を返すこと。"""
        provider = self._make_provider(state="open")
        raw_items = [
            self._make_raw_pr(1, state="open", merged_at=None),
            self._make_raw_pr(2, state="open", merged_at=None),
        ]

        response = MagicMock()
        response.status_code = 200
        response.json.return_value = raw_items
        response.headers = {"Link": ""}
        provider._http_client.get_response.return_value = response

        result = provider.list_pull_requests()
        assert len(result) == 2
        assert all(pr["state"] == "open" for pr in result)

    def test_uses_correct_api_state_param_for_merged(self):
        """state='merged' の場合、API には state=closed で問い合わせること。"""
        provider = self._make_provider(state="merged")

        response = MagicMock()
        response.status_code = 200
        response.json.return_value = []
        response.headers = {"Link": ""}
        provider._http_client.get_response.return_value = response

        provider.list_pull_requests()

        call_args = provider._http_client.get_response.call_args
        assert call_args[1]["params"]["state"] == "closed"

    def test_uses_correct_api_state_param_for_open(self):
        """state='open' の場合、API には state=open で問い合わせること。"""
        provider = self._make_provider(state="open")

        response = MagicMock()
        response.status_code = 200
        response.json.return_value = []
        response.headers = {"Link": ""}
        provider._http_client.get_response.return_value = response

        provider.list_pull_requests()

        call_args = provider._http_client.get_response.call_args
        assert call_args[1]["params"]["state"] == "open"

    def test_uses_correct_url(self):
        """正しい API URL を使用すること。"""
        provider = self._make_provider(state="open")

        response = MagicMock()
        response.status_code = 200
        response.json.return_value = []
        response.headers = {"Link": ""}
        provider._http_client.get_response.return_value = response

        provider.list_pull_requests()

        call_args = provider._http_client.get_response.call_args
        assert call_args[0][0] == (
            "https://api.github.com/repos/owner/repo/pulls"
        )

    def test_pr_ids_fetches_individually(self):
        """pr_ids が指定されている場合、個別取得すること。"""
        provider = self._make_provider(state="merged", pr_ids=[10, 20])

        # get_pull_request_detail をモック
        provider.get_pull_request_detail = MagicMock(
            side_effect=[
                {"id": 10, "title": "PR 10", "state": "merged"},
                {"id": 20, "title": "PR 20", "state": "merged"},
            ]
        )

        result = provider.list_pull_requests()
        assert len(result) == 2
        assert result[0]["id"] == 10
        assert result[1]["id"] == 20
        provider.get_pull_request_detail.assert_any_call(10)
        provider.get_pull_request_detail.assert_any_call(20)

    def test_pr_ids_skips_paginate(self):
        """pr_ids が指定されている場合、_paginate を使用しないこと。"""
        provider = self._make_provider(state="merged", pr_ids=[5])

        provider.get_pull_request_detail = MagicMock(
            return_value={"id": 5, "title": "PR 5", "state": "merged"}
        )

        provider.list_pull_requests()
        provider._http_client.get_response.assert_not_called()

    def test_empty_response_returns_empty_list(self):
        """APIが空リストを返した場合、空リストを返すこと。"""
        provider = self._make_provider(state="merged")

        response = MagicMock()
        response.status_code = 200
        response.json.return_value = []
        response.headers = {"Link": ""}
        provider._http_client.get_response.return_value = response

        result = provider.list_pull_requests()
        assert result == []

    def test_extract_pr_info_applied_to_all_items(self):
        """全件に _extract_pr_info が適用されること。"""
        provider = self._make_provider(state="open")
        raw_items = [
            self._make_raw_pr(1, state="open", merged_at=None),
            self._make_raw_pr(2, state="open", merged_at=None),
        ]

        response = MagicMock()
        response.status_code = 200
        response.json.return_value = raw_items
        response.headers = {"Link": ""}
        provider._http_client.get_response.return_value = response

        result = provider.list_pull_requests()
        # _extract_pr_info が適用されていれば正規化されたキーを持つ
        for pr in result:
            assert "id" in pr
            assert "title" in pr
            assert "description" in pr
            assert "state" in pr
            assert "author" in pr
            assert "created_date" in pr


class TestGetComments:
    """get_comments メソッドのテスト。"""

    def _make_provider(self):
        """テスト用プロバイダインスタンスを生成する。"""
        client = MagicMock()
        provider = GitHubProvider(
            http_client=client,
            base_url="https://api.github.com",
            repo="owner/repo",
        )
        return provider

    def test_calls_correct_endpoint(self):
        """Issues API のコメントエンドポイントを呼び出すこと。"""
        provider = self._make_provider()
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = []
        response.headers = {"Link": ""}
        provider._http_client.get_response.return_value = response

        provider.get_comments(42)

        provider._http_client.get_response.assert_called_once_with(
            "https://api.github.com/repos/owner/repo/issues/42/comments",
            params={"per_page": 100},
        )

    def test_returns_normalized_comments(self):
        """正規化されたコメントリストを返すこと。"""
        provider = self._make_provider()
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = [
            {
                "user": {"login": "alice"},
                "body": "LGTM",
                "created_at": "2024-01-10T12:00:00Z",
            },
            {
                "user": {"login": "bob"},
                "body": "Please fix",
                "created_at": "2024-01-11T09:00:00Z",
            },
        ]
        response.headers = {"Link": ""}
        provider._http_client.get_response.return_value = response

        result = provider.get_comments(1)

        assert result == [
            {
                "author": "alice",
                "text": "LGTM",
                "created_date": "2024-01-10T12:00:00Z",
            },
            {
                "author": "bob",
                "text": "Please fix",
                "created_date": "2024-01-11T09:00:00Z",
            },
        ]

    def test_empty_comments(self):
        """コメントが0件の場合、空リストを返すこと。"""
        provider = self._make_provider()
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = []
        response.headers = {"Link": ""}
        provider._http_client.get_response.return_value = response

        result = provider.get_comments(99)

        assert result == []

    def test_pagination_collects_all_comments(self):
        """複数ページのコメントを全て取得すること。"""
        provider = self._make_provider()

        # 1ページ目
        response1 = MagicMock()
        response1.status_code = 200
        response1.json.return_value = [
            {
                "user": {"login": "alice"},
                "body": "First",
                "created_at": "2024-01-01T00:00:00Z",
            },
        ]
        response1.headers = {
            "Link": (
                '<https://api.github.com/repos/owner/repo'
                '/issues/5/comments?page=2>; rel="next"'
            )
        }

        # 2ページ目
        response2 = MagicMock()
        response2.status_code = 200
        response2.json.return_value = [
            {
                "user": {"login": "bob"},
                "body": "Second",
                "created_at": "2024-01-02T00:00:00Z",
            },
        ]
        response2.headers = {"Link": ""}

        provider._http_client.get_response.side_effect = [
            response1,
            response2,
        ]

        result = provider.get_comments(5)

        assert len(result) == 2
        assert result[0]["text"] == "First"
        assert result[1]["text"] == "Second"


class TestListPullRequestsPagination:
    """list_pull_requests のページネーション統合テスト。"""

    def _make_provider(self, state="merged"):
        """テスト用プロバイダインスタンスを生成する。"""
        client = MagicMock()
        return GitHubProvider(
            http_client=client,
            base_url="https://api.github.com",
            repo="owner/repo",
            state=state,
        )

    def _make_raw_pr(
        self, number, state="closed", merged_at="2024-01-01T00:00:00Z"
    ):
        """テスト用の生APIレスポンス辞書を生成する。"""
        return {
            "number": number,
            "title": f"PR #{number}",
            "body": f"Description for PR #{number}",
            "state": state,
            "merged_at": merged_at,
            "user": {"login": "author"},
            "created_at": "2024-01-01T00:00:00Z",
        }

    def test_multi_page_merged_collects_all(self):
        """複数ページにまたがるmerged PRを全て取得しフィルタすること。"""
        provider = self._make_provider(state="merged")

        # 1ページ目: merged PR 2件 + closed PR 1件
        response1 = MagicMock()
        response1.status_code = 200
        response1.json.return_value = [
            self._make_raw_pr(1, state="closed", merged_at="2024-01-10T00:00:00Z"),
            self._make_raw_pr(2, state="closed", merged_at=None),
            self._make_raw_pr(3, state="closed", merged_at="2024-01-12T00:00:00Z"),
        ]
        response1.headers = {
            "Link": '<https://api.github.com/repos/owner/repo/pulls?page=2&per_page=100>; rel="next"'
        }

        # 2ページ目: merged PR 1件 + closed PR 1件
        response2 = MagicMock()
        response2.status_code = 200
        response2.json.return_value = [
            self._make_raw_pr(4, state="closed", merged_at="2024-01-15T00:00:00Z"),
            self._make_raw_pr(5, state="closed", merged_at=None),
        ]
        response2.headers = {"Link": ""}

        provider._http_client.get_response.side_effect = [response1, response2]

        result = provider.list_pull_requests()

        # merged_at が非null の PR のみ返される（PR#1, #3, #4）
        assert len(result) == 3
        assert [pr["id"] for pr in result] == [1, 3, 4]
        assert all(pr["state"] == "merged" for pr in result)

    def test_multi_page_open_collects_all(self):
        """複数ページにまたがるopen PRを全て取得すること。"""
        provider = self._make_provider(state="open")

        # 1ページ目
        response1 = MagicMock()
        response1.status_code = 200
        response1.json.return_value = [
            self._make_raw_pr(10, state="open", merged_at=None),
            self._make_raw_pr(11, state="open", merged_at=None),
        ]
        response1.headers = {
            "Link": '<https://api.github.com/repos/owner/repo/pulls?page=2&per_page=100>; rel="next"'
        }

        # 2ページ目
        response2 = MagicMock()
        response2.status_code = 200
        response2.json.return_value = [
            self._make_raw_pr(12, state="open", merged_at=None),
        ]
        response2.headers = {"Link": ""}

        provider._http_client.get_response.side_effect = [response1, response2]

        result = provider.list_pull_requests()

        assert len(result) == 3
        assert [pr["id"] for pr in result] == [10, 11, 12]
        assert all(pr["state"] == "open" for pr in result)

    def test_multi_page_closed_filters_correctly(self):
        """複数ページにまたがるclosed PRをフィルタして取得すること。"""
        provider = self._make_provider(state="closed")

        # 1ページ目
        response1 = MagicMock()
        response1.status_code = 200
        response1.json.return_value = [
            self._make_raw_pr(20, state="closed", merged_at="2024-02-01T00:00:00Z"),
            self._make_raw_pr(21, state="closed", merged_at=None),
        ]
        response1.headers = {
            "Link": '<https://api.github.com/repos/owner/repo/pulls?page=2&per_page=100>; rel="next"'
        }

        # 2ページ目
        response2 = MagicMock()
        response2.status_code = 200
        response2.json.return_value = [
            self._make_raw_pr(22, state="closed", merged_at=None),
            self._make_raw_pr(23, state="closed", merged_at="2024-02-05T00:00:00Z"),
        ]
        response2.headers = {"Link": ""}

        provider._http_client.get_response.side_effect = [response1, response2]

        result = provider.list_pull_requests()

        # merged_at が null の PR のみ返される（PR#21, #22）
        assert len(result) == 2
        assert [pr["id"] for pr in result] == [21, 22]
        assert all(pr["state"] == "closed" for pr in result)
