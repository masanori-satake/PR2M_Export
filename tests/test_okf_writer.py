"""OKF v0.3 出力（okf_writer / CLI連携 / プロバイダ抽出拡張）のテスト。"""

from pathlib import Path
from unittest.mock import MagicMock

import pytest
import yaml

from pr2m_export.markdown_writer import MarkdownWriter
from pr2m_export.okf_writer import OkfWriter, normalize_state, summarize_description
from pr2m_export.providers.bitbucket_dc import BitbucketDCProvider
from pr2m_export.providers.github import GitHubProvider
from pr2m_export.providers.github_enterprise import GitHubEnterpriseProvider

GENERATED_AT = "2027-01-01T03:20:00Z"


def make_pr(**overrides):
    pr = {
        "id": 42,
        "title": "Fix bug: crash on startup",
        "description": "起動時のクラッシュを直す。\n\n詳細は本文に書く。",
        "state": "MERGED",
        "author": "alice",
        "created_date": "2024-01-01T00:00:00Z",
        "url": "https://github.com/owner/repo/pull/42",
        "updated_date": "2024-01-15T10:00:00Z",
        "merged_date": "2024-01-15T10:00:00Z",
        "labels": ["bug", "urgent", "bug"],
        "repository": "owner/repo",
        "provider": "github",
        "comments": [{"author": "bob", "text": "LGTM", "created_date": "2024-01-02T00:00:00Z"}],
        "review_comments": [],
        "diff": "+fixed",
    }
    pr.update(overrides)
    return pr


def parse_frontmatter(document):
    assert document.startswith("---\n")
    _, frontmatter, body = document.split("---\n", 2)
    return yaml.safe_load(frontmatter), body


class TestNormalizeState:
    @pytest.mark.parametrize(
        "raw,expected",
        [
            ("open", "open"),
            ("OPEN", "open"),
            ("merged", "merged"),
            ("MERGED", "merged"),
            ("closed", "closed"),
            ("DECLINED", "declined"),
            ("declined", "declined"),
            ("", ""),
            (None, ""),
            ("SOMETHING", "something"),
        ],
    )
    def test_normalize_state(self, raw, expected):
        assert normalize_state(raw) == expected


class TestSummarizeDescription:
    def test_first_non_empty_line(self):
        assert summarize_description("\n\n  最初の行  です \n次の行") == "最初の行 です"

    def test_empty(self):
        assert summarize_description("") == ""
        assert summarize_description(None) == ""

    def test_truncates_long_line(self):
        result = summarize_description("あ" * 300)
        assert len(result) == 200
        assert result.endswith("…")


class TestFormatPrDocument:
    def test_frontmatter_full(self):
        document = OkfWriter(generated_at=GENERATED_AT).format_pr_document(make_pr(), repo_name="owner/repo")
        frontmatter, body = parse_frontmatter(document)

        assert frontmatter["type"] == "Pull Request"
        assert frontmatter["title"] == "Fix bug: crash on startup"
        assert frontmatter["description"] == "起動時のクラッシュを直す。"
        assert frontmatter["resource"] == "https://github.com/owner/repo/pull/42"
        assert frontmatter["tags"] == ["bug", "urgent"]
        assert frontmatter["sources"] == [
            {
                "id": "pr-42",
                "resource": "https://github.com/owner/repo/pull/42",
                "title": "Fix bug: crash on startup",
                "last_modified": "2024-01-15T10:00:00Z",
            }
        ]
        assert frontmatter["generated"] == {"by": "process:pr2m-export", "at": GENERATED_AT}
        assert frontmatter["x-pr2m-number"] == 42
        assert frontmatter["x-pr2m-state"] == "merged"
        assert frontmatter["x-pr2m-author"] == "alice"
        assert frontmatter["x-pr2m-created-at"] == "2024-01-01T00:00:00Z"
        assert frontmatter["x-pr2m-updated-at"] == "2024-01-15T10:00:00Z"
        assert frontmatter["x-pr2m-merged-at"] == "2024-01-15T10:00:00Z"
        assert frontmatter["x-pr2m-repository"] == "owner/repo"
        assert frontmatter["x-pr2m-provider"] == "github"

    def test_no_fabricated_lifecycle_keys(self):
        """status / verified / stale_after / superseded_by は捏造しないこと。"""
        document = OkfWriter(generated_at=GENERATED_AT).format_pr_document(make_pr())
        frontmatter, _ = parse_frontmatter(document)
        for key in ("status", "verified", "stale_after", "superseded_by"):
            assert key not in frontmatter

    def test_missing_optional_fields_are_omitted(self):
        pr = make_pr(url="", labels=[], updated_date="", merged_date="", description="")
        document = OkfWriter(generated_at=GENERATED_AT).format_pr_document(pr)
        frontmatter, _ = parse_frontmatter(document)
        for key in ("description", "resource", "tags", "sources", "x-pr2m-updated-at", "x-pr2m-merged-at"):
            assert key not in frontmatter
        assert frontmatter["type"] == "Pull Request"

    def test_non_rfc3339_updated_date_omitted_from_sources(self):
        pr = make_pr(updated_date="2024/01/15")
        document = OkfWriter(generated_at=GENERATED_AT).format_pr_document(pr)
        frontmatter, _ = parse_frontmatter(document)
        assert "last_modified" not in frontmatter["sources"][0]
        assert frontmatter["x-pr2m-updated-at"] == "2024/01/15"

    def test_yaml12_numeric_like_strings_stay_strings(self):
        """YAML 1.2で数値になる文字列（"08" 等）に引用符が付き型が保たれること。"""
        pr = make_pr(title="08", labels=["08", "1e3", "0o17"])
        document = OkfWriter(generated_at=GENERATED_AT).format_pr_document(pr)
        assert "title: '08'" in document
        assert "- '08'" in document
        assert "- '1e3'" in document
        assert "- '0o17'" in document
        # 数値型の項目は引用符なしのまま
        assert "x-pr2m-number: 42" in document
        frontmatter, _ = parse_frontmatter(document)
        assert frontmatter["title"] == "08"
        assert frontmatter["tags"] == ["08", "1e3", "0o17"]
        assert frontmatter["x-pr2m-number"] == 42

    def test_body_reuses_legacy_format_with_normalized_state(self):
        document = OkfWriter(generated_at=GENERATED_AT).format_pr_document(make_pr())
        _, body = parse_frontmatter(document)
        assert body.lstrip("\n").startswith("## PR #42: Fix bug: crash on startup")
        assert "**ステータス:** merged" in body
        assert "**URL:** https://github.com/owner/repo/pull/42" in body
        assert "LGTM" in body
        assert "+fixed" in body


class TestWriteBundle:
    def test_write_creates_index_and_concept_files(self, tmp_path):
        writer = OkfWriter(output_dir=str(tmp_path), overwrite=True, generated_at=GENERATED_AT)
        output_files = writer.write("owner/repo", [make_pr(), make_pr(id=43, title="Second", description="")])

        assert len(output_files) == 3
        index_path = Path(output_files[0])
        assert index_path.name == "index.md"
        assert index_path.parent.name == "owner_repo_PRs_okf"
        assert Path(output_files[1]).name == "pr-42.md"
        assert Path(output_files[2]).name == "pr-43.md"

        index_frontmatter, index_body = parse_frontmatter(index_path.read_text(encoding="utf-8"))
        assert index_frontmatter["okf_version"] == "0.3"
        assert isinstance(index_frontmatter["okf_version"], str)
        assert index_frontmatter["title"] == "owner/repo Pull Requests"
        assert "2 件" in index_frontmatter["description"]
        assert "* [PR #42: Fix bug: crash on startup](pr-42.md) - 起動時のクラッシュを直す。" in index_body
        assert "* [PR #43: Second](pr-43.md)" in index_body

    def test_write_empty_returns_empty(self, tmp_path):
        writer = OkfWriter(output_dir=str(tmp_path))
        assert writer.write("owner/repo", []) == []
        assert list(tmp_path.iterdir()) == []

    def test_no_overwrite_creates_suffixed_bundle(self, tmp_path):
        writer = OkfWriter(output_dir=str(tmp_path), overwrite=False, generated_at=GENERATED_AT)
        first = writer.write("owner/repo", [make_pr()])
        second = writer.write("owner/repo", [make_pr(id=99)])

        assert Path(first[0]).parent != Path(second[0]).parent
        assert "_PRs_okf_" in Path(second[0]).parent.name
        # 既存バンドルは書き換わっていない
        assert "pr-42.md" in Path(first[0]).read_text(encoding="utf-8")

    def test_overwrite_reuses_bundle_dir(self, tmp_path):
        writer = OkfWriter(output_dir=str(tmp_path), overwrite=True, generated_at=GENERATED_AT)
        first = writer.write("owner/repo", [make_pr()])
        second = writer.write("owner/repo", [make_pr()])
        assert Path(first[0]).parent == Path(second[0]).parent

    def test_stop_threshold_stops_before_next_pr(self, tmp_path):
        writer = OkfWriter(
            output_dir=str(tmp_path),
            stop_threshold_mb=0.000001,
            overwrite=True,
            generated_at=GENERATED_AT,
        )
        output_files = writer.write("owner/repo", [make_pr(), make_pr(id=43)])
        # index.md + 最初のPRのみ
        assert len(output_files) == 2
        index_body = Path(output_files[0]).read_text(encoding="utf-8")
        assert "pr-42.md" in index_body
        assert "pr-43.md" not in index_body

    def test_duplicate_pr_ids_get_distinct_filenames(self, tmp_path):
        writer = OkfWriter(output_dir=str(tmp_path), overwrite=True, generated_at=GENERATED_AT)
        output_files = writer.write("owner/repo", [make_pr(), make_pr()])
        names = [Path(path).name for path in output_files]
        assert names == ["index.md", "pr-42.md", "pr-42-2.md"]


class TestLegacyTruncationCount:
    def test_markdown_writer_reports_exported_count_when_truncated(self, tmp_path):
        """累計上限で打ち切った場合、収録したPR数だけを数えること。"""
        writer = MarkdownWriter(
            output_dir=str(tmp_path),
            max_mb=0.000001,
            stop_threshold_mb=0.000001,
            overwrite=True,
        )
        output_files = writer.write("owner/repo", [make_pr(), make_pr(id=43, title="Second")])
        assert writer.exported_pr_count == 1
        assert len(output_files) == 1
        content = Path(output_files[0]).read_text(encoding="utf-8")
        assert "PR #42" in content
        assert "PR #43" not in content


class TestLegacyFormatUnchanged:
    def test_legacy_output_has_no_frontmatter_and_no_new_keys(self, tmp_path):
        """追加キーを持つPRでも従来形式の出力は従来どおりであること。"""
        writer = MarkdownWriter(output_dir=str(tmp_path), overwrite=True)
        output_files = writer.write("owner/repo", [make_pr()])
        content = Path(output_files[0]).read_text(encoding="utf-8")
        assert content.startswith("# owner/repo Pull Requests\n")
        assert "## PR #42: Fix bug: crash on startup" in content
        assert "**ステータス:** MERGED" in content
        assert "x-pr2m-" not in content
        assert "type: Pull Request" not in content


class TestProviderExtraction:
    def test_github_extracts_okf_fields(self):
        provider = GitHubProvider(http_client=MagicMock(), base_url="https://api.github.com", repo="owner/repo")
        result = provider._extract_pr_info(
            {
                "number": 42,
                "title": "Fix bug",
                "body": "desc",
                "state": "closed",
                "merged_at": "2024-01-15T10:00:00Z",
                "updated_at": "2024-01-16T10:00:00Z",
                "html_url": "https://github.com/owner/repo/pull/42",
                "labels": [{"name": "bug"}, {"name": "urgent"}, {"color": "red"}],
                "user": {"login": "alice"},
                "created_at": "2024-01-01T00:00:00Z",
            }
        )
        assert result["url"] == "https://github.com/owner/repo/pull/42"
        assert result["updated_date"] == "2024-01-16T10:00:00Z"
        assert result["merged_date"] == "2024-01-15T10:00:00Z"
        assert result["labels"] == ["bug", "urgent"]
        assert result["repository"] == "owner/repo"
        assert result["provider"] == "github"

    def test_github_enterprise_provider_name(self):
        provider = GitHubEnterpriseProvider(
            http_client=MagicMock(), base_url="https://ghe.example.com/api/v3", repo="owner/repo"
        )
        result = provider._extract_pr_info(
            {
                "number": 1,
                "title": "T",
                "body": "",
                "state": "open",
                "merged_at": None,
                "user": {"login": "alice"},
                "created_at": "2024-01-01T00:00:00Z",
            }
        )
        assert result["provider"] == "github_enterprise"
        assert result["url"] == ""
        assert result["labels"] == []

    def _bitbucket_provider(self):
        return BitbucketDCProvider(
            http_client=MagicMock(),
            base_url="https://bitbucket.example.com/rest/api/1.0",
            repo="PROJ/my-repo",
        )

    def test_bitbucket_dc_extracts_okf_fields(self):
        provider = self._bitbucket_provider()
        result = provider._extract_pr_info(
            {
                "id": 7,
                "title": "Fix",
                "description": "desc",
                "state": "MERGED",
                "author": {"user": {"displayName": "Alice"}},
                "createdDate": 1700000000000,
                "updatedDate": 1700003600000,
                "closedDate": 1700007200000,
                "links": {
                    "self": [{"href": "https://bitbucket.example.com/projects/PROJ/repos/my-repo/pull-requests/7"}]
                },
            }
        )
        assert result["url"].endswith("/pull-requests/7")
        assert result["updated_date"].startswith("2023-")
        assert result["merged_date"].startswith("2023-")
        assert result["labels"] == []
        assert result["repository"] == "projects/PROJ/repos/my-repo"
        assert result["provider"] == "bitbucket_dc"

    def test_bitbucket_dc_declined_has_no_merged_date(self):
        provider = self._bitbucket_provider()
        result = provider._extract_pr_info(
            {
                "id": 8,
                "title": "No",
                "description": "",
                "state": "DECLINED",
                "author": {"user": {"displayName": "Alice"}},
                "createdDate": 1700000000000,
                "closedDate": 1700007200000,
                "links": {"html": {"href": "https://bitbucket.example.com/pr/8"}},
            }
        )
        assert result["merged_date"] == ""
        assert result["updated_date"] == ""
        assert result["url"] == "https://bitbucket.example.com/pr/8"


class TestCliOkf:
    def test_parse_args_output_format(self, monkeypatch):
        from pr2m_export.cli import _parse_args

        monkeypatch.setattr("sys.argv", ["pr2m_export"])
        assert _parse_args().output_format is None
        monkeypatch.setattr("sys.argv", ["pr2m_export", "--output-format", "okf"])
        assert _parse_args().output_format == "okf"

    def test_config_default_output_format_is_markdown(self):
        from pr2m_export.config import load_config

        config = load_config(
            {"base_url": "https://github.com", "token": "dummy", "repo": "owner/repo"},
            config_path="/nonexistent/pr2m_config.yaml",
        )
        assert config["output_format"] == "markdown"

    def test_invalid_output_format_exits(self):
        from pr2m_export.cli import _output_format

        with pytest.raises(SystemExit):
            _output_format({"output_format": "yaml"})
        assert _output_format({"output_format": " OKF "}) == "okf"
        assert _output_format({}) == "markdown"

    def _mock_provider(self):
        provider = MagicMock()
        provider._provider_name = "github"
        provider.get_pull_request_detail.return_value = {
            "id": 42,
            "title": "Fix bug",
            "description": "desc",
            "state": "merged",
            "author": "alice",
            "created_date": "2024-01-01T00:00:00Z",
            "url": "https://github.com/owner/repo/pull/42",
            "updated_date": "2024-01-15T10:00:00Z",
            "merged_date": "2024-01-15T10:00:00Z",
            "labels": ["bug"],
            "repository": "owner/repo",
            "provider": "github",
        }
        provider.get_comments.return_value = []
        provider.get_review_comments.return_value = []
        provider.get_diff.return_value = ""
        return provider

    def test_preview_okf_shows_concept_document_only(self, capsys):
        from pr2m_export.cli import _run_preview

        config = {"repo": "owner/repo", "output_format": "okf"}
        _run_preview(self._mock_provider(), config, [{"id": 42}])
        captured = capsys.readouterr()
        assert captured.out.startswith("---\n")
        assert "type: Pull Request" in captured.out
        assert "okf_version" not in captured.out
        assert "index.md は含まれません" in captured.err

    def _run_normal_quiet(self, config, pr_ids=None):
        """進捗表示を差し替えて _run_normal を実行する（既存テストと同じ方式）。"""
        import io
        from unittest.mock import patch

        from pr2m_export.cli import _run_normal
        from pr2m_export.progress import ProgressDisplay

        original_init = ProgressDisplay.__init__

        def patched_init(self_pd, total, stream=None):
            original_init(self_pd, total, stream=io.StringIO())

        with patch.object(ProgressDisplay, "__init__", patched_init):
            _run_normal(self._mock_provider(), config, [{"id": pr_id} for pr_id in (pr_ids or [42])])

    def test_run_normal_okf_writes_bundle(self, tmp_path, capsys):
        config = {
            "repo": "owner/repo",
            "output_dir": str(tmp_path),
            "output_format": "okf",
            "overwrite": True,
        }
        self._run_normal_quiet(config)
        captured = capsys.readouterr()
        assert "エクスポート完了: 2 ファイル, 1 PR" in captured.out
        bundle = tmp_path / "owner_repo_PRs_okf"
        assert (bundle / "index.md").exists()
        assert (bundle / "pr-42.md").exists()

    def test_run_normal_okf_truncation_reports_exported_count(self, tmp_path, capsys):
        """累計上限で打ち切った場合、収録されたPR数だけを表示すること。"""
        config = {
            "repo": "owner/repo",
            "output_dir": str(tmp_path),
            "output_format": "okf",
            "overwrite": True,
            "stop_threshold_mb": 0.000001,
        }
        self._run_normal_quiet(config, pr_ids=[42, 43])
        captured = capsys.readouterr()
        assert "エクスポート完了: 2 ファイル, 1 PR" in captured.out
        assert "1 PR は未収録です" in captured.out

    def test_run_normal_markdown_truncation_reports_exported_count(self, tmp_path, capsys):
        """従来形式でも打ち切り時は収録されたPR数だけを表示すること。"""
        config = {
            "repo": "owner/repo",
            "output_dir": str(tmp_path),
            "overwrite": True,
            "max_mb": 0.000001,
            "stop_threshold_mb": 0.000001,
        }
        self._run_normal_quiet(config, pr_ids=[42, 43])
        captured = capsys.readouterr()
        assert "エクスポート完了: 1 ファイル, 1 PR" in captured.out
        assert "1 PR は未収録です" in captured.out

    def test_run_normal_default_writes_legacy_file(self, tmp_path, capsys):
        config = {"repo": "owner/repo", "output_dir": str(tmp_path), "overwrite": True}
        self._run_normal_quiet(config)
        captured = capsys.readouterr()
        assert "エクスポート完了: 1 ファイル, 1 PR" in captured.out
        assert (tmp_path / "owner_repo_PRs.md").exists()
