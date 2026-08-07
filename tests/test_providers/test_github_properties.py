"""GitHubProvider のプロパティテスト。"""

from unittest.mock import MagicMock

from hypothesis import given
from hypothesis import strategies as st

from pr2m_export.providers.github import GitHubProvider


class TestExtractReviewCommentProperty:
    """レビューコメント抽出と行番号フォールバックのプロパティテスト。"""

    def _make_provider(self):
        client = MagicMock()
        return GitHubProvider(
            http_client=client,
            base_url="https://api.github.com",
            repo="o/r",
        )

    @given(
        line=st.one_of(st.none(), st.integers(min_value=1)),
        original_line=st.one_of(st.none(), st.integers(min_value=1)),
        login=st.one_of(st.none(), st.text()),
        body=st.one_of(st.none(), st.text()),
        path=st.text(min_size=1),
        created_at=st.text(min_size=1),
    )
    def test_review_comment_line_fallback(
        self, line, original_line, login, body, path, created_at
    ):
        """任意の line/original_line 組合せでフォールバックが正しいこと。

        **Validates: Requirements 4.2**
        """
        provider = self._make_provider()
        user = {"login": login} if login is not None else None
        raw = {
            "user": user,
            "body": body,
            "path": path,
            "created_at": created_at,
        }
        if line is not None:
            raw["line"] = line
        if original_line is not None:
            raw["original_line"] = original_line

        result = provider._extract_review_comment(raw)

        # 全必須キーの存在を検証
        assert "author" in result
        assert "text" in result
        assert "file_path" in result
        assert "line" in result
        assert "created_date" in result

        # line フォールバックロジックの正確性
        if line is not None:
            assert result["line"] == line
        elif original_line is not None:
            assert result["line"] == original_line
        else:
            assert result["line"] == 0

        # 型の検証
        assert isinstance(result["line"], int)
        assert isinstance(result["author"], str)
        assert isinstance(result["text"], str)
        assert isinstance(result["file_path"], str)
        assert isinstance(result["created_date"], str)


class TestExtractPrInfoProperty:
    """PR詳細抽出の完全性プロパティテスト。"""

    def _make_provider(self):
        client = MagicMock()
        return GitHubProvider(
            http_client=client,
            base_url="https://api.github.com",
            repo="o/r",
        )

    @given(
        number=st.integers(min_value=1),
        title=st.text(min_size=1),
        body=st.one_of(st.none(), st.text()),
        state=st.sampled_from(["open", "closed"]),
        merged_at=st.one_of(st.none(), st.text(min_size=1)),
        login=st.one_of(st.none(), st.text()),
        created_at=st.text(min_size=1),
    )
    def test_extract_pr_info_always_returns_all_keys(
        self, number, title, body, state, merged_at, login, created_at
    ):
        """任意の有効なPRレスポンスに対して全キーが含まれること。

        **Validates: Requirements 2.2**
        """
        provider = self._make_provider()
        user = {"login": login} if login is not None else None
        raw = {
            "number": number,
            "title": title,
            "body": body,
            "state": state,
            "merged_at": merged_at,
            "user": user,
            "created_at": created_at,
        }
        result = provider._extract_pr_info(raw)

        # 全必須キーの存在を検証
        assert "id" in result
        assert "title" in result
        assert "description" in result
        assert "state" in result
        assert "author" in result
        assert "created_date" in result

        # 型の検証
        assert isinstance(result["id"], int)
        assert isinstance(result["title"], str)
        assert isinstance(result["description"], str)
        assert isinstance(result["state"], str)
        assert isinstance(result["author"], str)
        assert isinstance(result["created_date"], str)

        # state は有効な共通ステータス語彙
        assert result["state"] in ("open", "merged", "closed")
