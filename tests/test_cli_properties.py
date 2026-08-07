"""CLI プロバイダ選択ロジックのプロパティテスト。"""

import contextlib
import io
from unittest.mock import MagicMock, patch

from hypothesis import given, settings
from hypothesis import strategies as st

from pr2m_export.cli import (
    _detect_provider_by_url,
    _run_normal,
    _run_preview,
    _select_provider,
)
from pr2m_export.markdown_writer import MarkdownWriter
from pr2m_export.providers.bitbucket_dc import BitbucketDCProvider
from pr2m_export.providers.github import GitHubProvider
from pr2m_export.providers.github_enterprise import GitHubEnterpriseProvider

_VALID_PROVIDERS = {"github", "github-enterprise", "bitbucket-dc"}


class TestProviderExplicitPriorityProperty:
    """provider 明示指定の優先性プロパティテスト。"""

    @given(
        provider_name=st.sampled_from(["github", "github-enterprise", "bitbucket-dc"]),
        base_url=st.text(min_size=1, max_size=200),
    )
    def test_explicit_provider_always_matches_name(self, provider_name, base_url):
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


# Feature: 0005_progress-and-preview, Property 5: 進捗出力はstderrのみ
class TestProgressOutputStderrOnlyProperty:
    """進捗出力はstderrのみに書き込まれるプロパティテスト。"""

    @given(
        pr_list=st.lists(
            st.fixed_dictionaries({"id": st.integers(min_value=1)}),
            min_size=1,
            max_size=5,
        ),
    )
    @settings(max_examples=100)
    def test_progress_output_only_on_stderr(self, pr_list):
        """通常モードで処理した場合、進捗関連の出力はすべて stderr に
        書き込まれ、stdout には一切書き込まれない。

        **Validates: Requirements 1.5**
        """
        # プロバイダのモック
        mock_provider = MagicMock()
        mock_provider.get_pull_request_detail.return_value = {
            "id": 1,
            "title": "Test PR",
            "description": "desc",
            "state": "merged",
            "author": "user",
            "created_date": "2024-01-01",
        }
        mock_provider.get_comments.return_value = []
        mock_provider.get_review_comments.return_value = []
        mock_provider.get_diff.return_value = ""

        config = {
            "repo": "owner/repo",
            "output_dir": "output",
            "overwrite": False,
        }

        stdout_capture = io.StringIO()
        stderr_capture = io.StringIO()

        with contextlib.ExitStack() as stack:
            mock_writer_cls = stack.enter_context(patch("pr2m_export.cli.MarkdownWriter"))
            stack.enter_context(
                patch(
                    "pr2m_export.progress.ProgressDisplay.__init__",
                    lambda self, total, stream=None: (
                        setattr(self, "_total", total),
                        setattr(self, "_stream", stderr_capture),
                        setattr(self, "_start_time", 0.0),
                    )[-1],
                )
            )
            stack.enter_context(patch("pr2m_export.progress.time.time", return_value=1.0))
            stack.enter_context(contextlib.redirect_stdout(stdout_capture))
            mock_writer_cls.return_value.write.return_value = []
            _run_normal(mock_provider, config, pr_list)

        stdout_output = stdout_capture.getvalue()
        stderr_output = stderr_capture.getvalue()

        # stdout には進捗関連の文字列が含まれない
        assert "対象PR:" not in stdout_output
        assert "[" not in stdout_output or "エクスポート完了" in stdout_output
        assert "処理完了:" not in stdout_output
        assert "残り" not in stdout_output

        # stderr には進捗関連の文字列が含まれる
        assert "対象PR:" in stderr_output
        assert "処理完了:" in stderr_output


# Feature: 0005_progress-and-preview, Property 6: プレビューモードは1件のみ処理
class TestPreviewModeSinglePrProperty:
    """プレビューモードは1件のみ処理するプロパティテスト。"""

    @given(
        pr_list=st.lists(
            st.fixed_dictionaries({"id": st.integers(min_value=1)}),
            min_size=1,
            max_size=10,
        ),
    )
    @settings(max_examples=100)
    def test_preview_mode_processes_only_first_pr(self, pr_list):
        """プレビューモードで処理した場合、PR詳細取得は正確に1回である。

        **Validates: Requirements 3.2**
        """
        # プロバイダのモック
        mock_provider = MagicMock()
        mock_provider.get_pull_request_detail.return_value = {
            "id": pr_list[0]["id"],
            "title": "Test PR",
            "description": "desc",
            "state": "merged",
            "author": "user",
            "created_date": "2024-01-01",
        }
        mock_provider.get_comments.return_value = []
        mock_provider.get_review_comments.return_value = []
        mock_provider.get_diff.return_value = ""

        config = {"repo": "owner/repo"}

        stdout_capture = io.StringIO()
        stderr_capture = io.StringIO()

        with contextlib.redirect_stdout(stdout_capture), contextlib.redirect_stderr(stderr_capture):
            _run_preview(mock_provider, config, pr_list)

        # PR詳細取得は正確に1回
        mock_provider.get_pull_request_detail.assert_called_once()
        # 最初のPRのIDで呼ばれている
        mock_provider.get_pull_request_detail.assert_called_once_with(pr_list[0]["id"])


# Feature: 0005_progress-and-preview, Property 7: プレビューモードは通常モードと同一のMarkdownを生成
class TestPreviewMarkdownConsistencyProperty:
    """プレビューモードは通常モードと同一のMarkdownを生成するプロパティテスト。"""

    @given(
        pr_id=st.integers(min_value=1, max_value=99999),
        title=st.text(min_size=1, max_size=100),
        description=st.text(max_size=200),
        state=st.sampled_from(["merged", "open", "closed"]),
        author=st.text(min_size=1, max_size=50),
        created_date=st.text(min_size=1, max_size=30),
    )
    @settings(max_examples=100)
    def test_preview_output_matches_format_pr(self, pr_id, title, description, state, author, created_date):
        """プレビューモードの stdout 出力に含まれるPR部分は
        MarkdownWriter._format_pr() に同一のPRデータを渡した結果と等しい。

        **Validates: Requirements 4.1**
        """
        complete_pr = {
            "id": pr_id,
            "title": title,
            "description": description,
            "state": state,
            "author": author,
            "created_date": created_date,
            "comments": [],
            "review_comments": [],
            "diff": "",
        }

        # プロバイダのモック
        mock_provider = MagicMock()
        mock_provider.get_pull_request_detail.return_value = {
            "id": pr_id,
            "title": title,
            "description": description,
            "state": state,
            "author": author,
            "created_date": created_date,
        }
        mock_provider.get_comments.return_value = []
        mock_provider.get_review_comments.return_value = []
        mock_provider.get_diff.return_value = ""

        config = {"repo": "owner/repo"}
        pr_list = [{"id": pr_id}]

        stdout_capture = io.StringIO()
        stderr_capture = io.StringIO()

        with contextlib.redirect_stdout(stdout_capture), contextlib.redirect_stderr(stderr_capture):
            _run_preview(mock_provider, config, pr_list)

        stdout_output = stdout_capture.getvalue()

        # MarkdownWriter._format_pr() の結果を取得
        writer = MarkdownWriter()
        expected_pr_markdown = writer._format_pr(complete_pr)

        # stdout に _format_pr の結果が含まれる
        assert expected_pr_markdown in stdout_output


# Feature: 0005_progress-and-preview, Property 8: プレビューモードは進捗表示を抑制
class TestPreviewModeSuppressesProgressProperty:
    """プレビューモードは進捗表示を抑制するプロパティテスト。"""

    @given(
        pr_list=st.lists(
            st.fixed_dictionaries({"id": st.integers(min_value=1)}),
            min_size=1,
            max_size=5,
        ),
    )
    @settings(max_examples=100)
    def test_preview_mode_suppresses_progress(self, pr_list):
        """プレビューモードで処理した場合、stderr に進捗情報が出力されない。

        **Validates: Requirements 5.1**
        """
        # プロバイダのモック
        mock_provider = MagicMock()
        mock_provider.get_pull_request_detail.return_value = {
            "id": pr_list[0]["id"],
            "title": "Test PR",
            "description": "desc",
            "state": "merged",
            "author": "user",
            "created_date": "2024-01-01",
        }
        mock_provider.get_comments.return_value = []
        mock_provider.get_review_comments.return_value = []
        mock_provider.get_diff.return_value = ""

        config = {"repo": "owner/repo"}

        stdout_capture = io.StringIO()
        stderr_capture = io.StringIO()

        with contextlib.redirect_stdout(stdout_capture), contextlib.redirect_stderr(stderr_capture):
            _run_preview(mock_provider, config, pr_list)

        stderr_output = stderr_capture.getvalue()

        # stderr に進捗情報が含まれない
        assert "対象PR:" not in stderr_output
        assert "[1/" not in stderr_output
        assert "処理完了:" not in stderr_output

        # プレビューモード開始メッセージは期待される
        assert "プレビューモード:" in stderr_output
