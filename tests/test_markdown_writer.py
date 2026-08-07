"""markdown_writer.py モジュールのスモークテスト。基本的なMarkdown生成とファイル出力を検証する。"""

import os
import tempfile

from pr2m_export.markdown_writer import MarkdownWriter


class TestMarkdownWriterImport:
    """MarkdownWriter モジュールのインポート検証。"""

    def test_import_module(self):
        """モジュールが正常にインポートできることを検証する。"""
        from pr2m_export import markdown_writer

        assert hasattr(markdown_writer, "MarkdownWriter")

    def test_instantiate_default(self):
        """デフォルト設定でインスタンス化できることを検証する。"""
        writer = MarkdownWriter()
        assert writer is not None

    def test_instantiate_with_all_options(self):
        """全オプション指定でインスタンス化できることを検証する。"""
        writer = MarkdownWriter(
            output_dir="custom_output",
            max_mb=10.0,
            stop_threshold_mb=50.0,
            overwrite=True,
        )
        assert writer is not None


class TestMarkdownWriterFormatPr:
    """単一PR の Markdown 生成検証。"""

    def test_format_pr_basic(self):
        """基本的なPR情報がMarkdown文字列に変換されることを検証する。"""
        writer = MarkdownWriter()
        pr = {
            "id": 1,
            "title": "テスト PR",
            "state": "MERGED",
            "author": "テスト太郎",
            "created_date": "2023-11-14T22:13:20+00:00",
            "description": "PRの説明文です。",
            "comments": [],
            "review_comments": [],
            "diff": "",
        }
        result = writer._format_pr(pr)

        assert "## PR #1: テスト PR" in result
        assert "**ステータス:** MERGED" in result
        assert "**作成者:** テスト太郎" in result
        assert "PRの説明文です。" in result

    def test_format_pr_with_comments(self):
        """コメント付きPRが正しくフォーマットされることを検証する。"""
        writer = MarkdownWriter()
        pr = {
            "id": 2,
            "title": "コメント付きPR",
            "state": "OPEN",
            "author": "Author",
            "created_date": "2023-01-01T00:00:00+00:00",
            "description": "",
            "comments": [
                {
                    "author": "Reviewer",
                    "text": "LGTMです",
                    "created_date": "2023-01-02T00:00:00+00:00",
                }
            ],
            "review_comments": [],
            "diff": "",
        }
        result = writer._format_pr(pr)

        assert "### コメント" in result
        assert "Reviewer" in result
        assert "LGTMです" in result

    def test_format_pr_with_diff(self):
        """差分情報付きPRが正しくフォーマットされることを検証する。"""
        writer = MarkdownWriter()
        pr = {
            "id": 3,
            "title": "差分付きPR",
            "state": "MERGED",
            "author": "Author",
            "created_date": "2023-01-01T00:00:00+00:00",
            "description": "",
            "comments": [],
            "review_comments": [],
            "diff": "+added line\n-removed line",
        }
        result = writer._format_pr(pr)

        assert "### 差分" in result
        assert "```diff" in result
        assert "+added line" in result


class TestMarkdownWriterWrite:
    """ファイル出力の基本動作検証。"""

    def test_write_single_pr(self):
        """単一PRがファイルに正常出力されることを検証する。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            writer = MarkdownWriter(output_dir=tmpdir, overwrite=True)
            prs = [
                {
                    "id": 1,
                    "title": "Test PR",
                    "state": "MERGED",
                    "author": "Author",
                    "created_date": "2023-11-14T22:13:20+00:00",
                    "description": "Description",
                    "comments": [],
                    "review_comments": [],
                    "diff": "",
                }
            ]
            output_files = writer.write("my-repo", prs)

            assert len(output_files) == 1
            assert os.path.exists(output_files[0])
            with open(output_files[0], encoding="utf-8") as f:
                content = f.read()
            assert "# my-repo Pull Requests" in content
            assert "## PR #1: Test PR" in content

    def test_write_empty_prs_returns_empty(self):
        """PR数が0件の場合に空リストが返ることを検証する。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            writer = MarkdownWriter(output_dir=tmpdir)
            output_files = writer.write("my-repo", [])

            assert output_files == []

    def test_write_creates_output_dir(self):
        """出力ディレクトリが自動作成されることを検証する。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_dir = os.path.join(tmpdir, "new_dir", "sub_dir")
            writer = MarkdownWriter(output_dir=output_dir, overwrite=True)
            prs = [
                {
                    "id": 1,
                    "title": "Test",
                    "state": "MERGED",
                    "author": "A",
                    "created_date": "2023-01-01T00:00:00+00:00",
                    "description": "",
                    "comments": [],
                    "review_comments": [],
                    "diff": "",
                }
            ]
            output_files = writer.write("repo", prs)

            assert len(output_files) == 1
            assert os.path.isdir(output_dir)


class TestMarkdownWriterSanitize:
    """ファイル名のサニタイズ検証。"""

    def test_sanitize_special_characters(self):
        """特殊文字がアンダースコアに置換されることを検証する。"""
        writer = MarkdownWriter()
        result = writer._sanitize_filename('repo/name:with*bad?"chars')
        assert "/" not in result
        assert ":" not in result
        assert "*" not in result
        assert "?" not in result
        assert '"' not in result
