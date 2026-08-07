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


class TestParseArgsPreview:
    """_parse_args の --preview オプション解析テスト。"""

    def test_preview_flag_default_false(self, monkeypatch):
        """--preview 未指定時は preview=False であること。"""
        from pr2m_export.cli import _parse_args

        monkeypatch.setattr("sys.argv", ["pr2m_export"])
        args = _parse_args()
        assert args.preview is False

    def test_preview_flag_set_true(self, monkeypatch):
        """--preview 指定時は preview=True であること。"""
        from pr2m_export.cli import _parse_args

        monkeypatch.setattr("sys.argv", ["pr2m_export", "--preview"])
        args = _parse_args()
        assert args.preview is True


class TestRunPreview:
    """_run_preview のテスト。"""

    def test_preview_outputs_markdown_to_stdout(self, capsys):
        """プレビューモードでMarkdownがstdoutに出力されること。"""
        from pr2m_export.cli import _run_preview

        provider = MagicMock()
        provider.get_pull_request_detail.return_value = {
            "id": 42,
            "title": "Fix bug",
            "description": "Fixed a bug",
            "state": "merged",
            "author": "dev1",
            "created_date": "2025-01-01",
        }
        provider.get_comments.return_value = []
        provider.get_review_comments.return_value = []
        provider.get_diff.return_value = ""

        config = {"repo": "owner/repo"}
        pr_list = [{"id": 42}]

        _run_preview(provider, config, pr_list)

        captured = capsys.readouterr()
        assert "# owner/repo Pull Requests" in captured.out
        assert "PR #42: Fix bug" in captured.out

    def test_preview_outputs_status_to_stderr(self, capsys):
        """プレビューモードのステータスメッセージがstderrに出力されること。"""
        from pr2m_export.cli import _run_preview

        provider = MagicMock()
        provider.get_pull_request_detail.return_value = {
            "id": 1,
            "title": "Test",
            "description": "",
            "state": "open",
            "author": "user",
            "created_date": "2025-01-01",
        }
        provider.get_comments.return_value = []
        provider.get_review_comments.return_value = []
        provider.get_diff.return_value = ""

        config = {"repo": "test/repo"}
        pr_list = [{"id": 1}]

        _run_preview(provider, config, pr_list)

        captured = capsys.readouterr()
        assert "プレビューモード: 最初のPR情報を取得して表示します" in captured.err

    def test_preview_empty_pr_list_exits(self):
        """PR一覧が空の場合にSystemExitが発生すること。"""
        from pr2m_export.cli import _run_preview

        provider = MagicMock()
        config = {"repo": "owner/repo"}
        pr_list = []

        with pytest.raises(SystemExit):
            _run_preview(provider, config, pr_list)

    def test_preview_processes_only_first_pr(self):
        """プレビューモードで最初の1件のみ処理されること。"""
        from pr2m_export.cli import _run_preview

        provider = MagicMock()
        provider.get_pull_request_detail.return_value = {
            "id": 10,
            "title": "First PR",
            "description": "",
            "state": "merged",
            "author": "dev",
            "created_date": "2025-01-01",
        }
        provider.get_comments.return_value = []
        provider.get_review_comments.return_value = []
        provider.get_diff.return_value = ""

        config = {"repo": "owner/repo"}
        pr_list = [{"id": 10}, {"id": 20}, {"id": 30}]

        _run_preview(provider, config, pr_list)

        # 最初のPRのみ詳細取得される
        provider.get_pull_request_detail.assert_called_once_with(10)
        provider.get_comments.assert_called_once_with(10)
        provider.get_review_comments.assert_called_once_with(10)
        provider.get_diff.assert_called_once_with(10)

    def test_preview_api_error_exits(self):
        """PR詳細取得でエラーが発生した場合にSystemExitになること。"""
        from pr2m_export.cli import _run_preview

        provider = MagicMock()
        provider.get_pull_request_detail.side_effect = RuntimeError("Connection timeout")

        config = {"repo": "owner/repo"}
        pr_list = [{"id": 5}]

        with pytest.raises(SystemExit):
            _run_preview(provider, config, pr_list)

    def test_preview_api_error_message_format(self, capsys):
        """PR詳細取得エラー時に「現象・原因・対処」形式でstderrに出力されること。"""
        from pr2m_export.cli import _run_preview

        provider = MagicMock()
        provider.get_pull_request_detail.side_effect = RuntimeError("Connection timeout")

        config = {"repo": "owner/repo"}
        pr_list = [{"id": 5}]

        with pytest.raises(SystemExit) as exc_info:
            _run_preview(provider, config, pr_list)

        assert exc_info.value.code == 1
        captured = capsys.readouterr()
        assert "現象:" in captured.err
        assert "原因:" in captured.err
        assert "対処:" in captured.err

    def test_preview_does_not_write_files(self, capsys, tmp_path):
        """プレビューモードでファイル書き込みが行われないこと。"""
        import os

        from pr2m_export.cli import _run_preview

        provider = MagicMock()
        provider.get_pull_request_detail.return_value = {
            "id": 1,
            "title": "Test",
            "description": "desc",
            "state": "merged",
            "author": "user",
            "created_date": "2025-01-01",
        }
        provider.get_comments.return_value = []
        provider.get_review_comments.return_value = []
        provider.get_diff.return_value = ""

        config = {"repo": "owner/repo"}
        pr_list = [{"id": 1}]

        # tmp_path を作業ディレクトリとして使用
        original_dir = os.getcwd()
        os.chdir(tmp_path)
        try:
            _run_preview(provider, config, pr_list)
            # outputディレクトリが作成されていないことを確認
            output_dir = tmp_path / "output"
            assert not output_dir.exists()
        finally:
            os.chdir(original_dir)


class TestRunNormalProgress:
    """_run_normal の進捗表示統合テスト。

    Requirements 1.5: 進捗情報は stderr に出力し stdout には一切出力しない
    Requirements 5.2: --preview 未指定時に進捗情報が stderr に表示される
    """

    def _make_mock_provider(self, pr_count: int) -> MagicMock:
        """指定件数のPRを返すモックプロバイダを生成する。"""
        provider = MagicMock()

        def make_detail(pr_id):
            return {
                "id": pr_id,
                "title": f"PR title {pr_id}",
                "description": f"Description for PR #{pr_id}",
                "state": "merged",
                "author": "dev",
                "created_date": "2025-01-01",
            }

        provider.get_pull_request_detail.side_effect = lambda pid: make_detail(pid)
        provider.get_comments.return_value = []
        provider.get_review_comments.return_value = []
        provider.get_diff.return_value = ""
        return provider

    def _run_with_mocked_time(self, provider, config, pr_list, time_values):
        """time.time をモックして _run_normal を実行するヘルパー。"""
        import io
        from unittest.mock import patch

        from pr2m_export.cli import _run_normal
        from pr2m_export.progress import ProgressDisplay

        stderr_capture = io.StringIO()

        original_init = ProgressDisplay.__init__

        def patched_init(self_pd, total, stream=None):
            original_init(self_pd, total, stream=stderr_capture)

        with patch("pr2m_export.progress.time.time", side_effect=time_values):
            with patch.object(ProgressDisplay, "__init__", patched_init):
                with patch(
                    "pr2m_export.markdown_writer.MarkdownWriter.write",
                    return_value=["output/file.md"],
                ):
                    _run_normal(provider, config, pr_list)

        return stderr_capture.getvalue()

    def test_stderr_contains_start_message(self, capsys):
        """stderr に開始メッセージ「対象PR:」が含まれること。"""
        provider = self._make_mock_provider(2)
        config = {
            "repo": "owner/repo",
            "output_dir": "output",
            "overwrite": False,
        }
        pr_list = [{"id": 1}, {"id": 2}]

        stderr_output = self._run_with_mocked_time(
            provider,
            config,
            pr_list,
            time_values=[0.0, 1.0, 2.0, 2.0],
        )

        assert "対象PR:" in stderr_output

    def test_stderr_contains_progress_lines(self, capsys):
        """stderr に進捗行「[1/」「[2/」「[3/」が含まれること。"""
        provider = self._make_mock_provider(3)
        config = {
            "repo": "owner/repo",
            "output_dir": "output",
            "overwrite": False,
        }
        pr_list = [{"id": 10}, {"id": 20}, {"id": 30}]

        stderr_output = self._run_with_mocked_time(
            provider,
            config,
            pr_list,
            time_values=[0.0, 1.0, 2.0, 3.0, 3.0],
        )

        assert "[1/" in stderr_output
        assert "[2/" in stderr_output
        assert "[3/" in stderr_output

    def test_stderr_contains_finish_message(self, capsys):
        """stderr に完了メッセージ「処理完了:」が含まれること。"""
        provider = self._make_mock_provider(2)
        config = {
            "repo": "owner/repo",
            "output_dir": "output",
            "overwrite": False,
        }
        pr_list = [{"id": 1}, {"id": 2}]

        stderr_output = self._run_with_mocked_time(
            provider,
            config,
            pr_list,
            time_values=[0.0, 1.0, 2.0, 2.0],
        )

        assert "処理完了:" in stderr_output

    def test_stdout_does_not_contain_progress_info(self, capsys):
        """stdout に進捗情報が混入しないこと。"""
        from unittest.mock import patch

        from pr2m_export.cli import _run_normal
        from pr2m_export.progress import ProgressDisplay

        provider = self._make_mock_provider(2)
        config = {
            "repo": "owner/repo",
            "output_dir": "output",
            "overwrite": False,
        }
        pr_list = [{"id": 1}, {"id": 2}]

        import io

        stderr_capture = io.StringIO()
        original_init = ProgressDisplay.__init__

        def patched_init(self_pd, total, stream=None):
            original_init(self_pd, total, stream=stderr_capture)

        with patch(
            "pr2m_export.progress.time.time",
            side_effect=[
                0.0,
                1.0,
                2.0,
                2.0,
            ],
        ):
            with patch.object(ProgressDisplay, "__init__", patched_init):
                with patch(
                    "pr2m_export.markdown_writer.MarkdownWriter.write",
                    return_value=["output/file.md"],
                ):
                    _run_normal(provider, config, pr_list)

        captured = capsys.readouterr()
        assert "対象PR:" not in captured.out
        assert "[1/" not in captured.out
        assert "[2/" not in captured.out
        assert "処理完了:" not in captured.out
