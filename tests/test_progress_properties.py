"""ProgressDisplay のプロパティベーステスト。"""

import math

from hypothesis import given, settings
from hypothesis import strategies as st

from pr2m_export.progress import ProgressDisplay


# Feature: 0005_progress-and-preview, Property 1: タイトル切り詰めの正確性
class TestTruncateTitleProperty:
    """タイトル切り詰めの正確性プロパティテスト。

    For any Unicode文字列 title に対して、truncate_title(title, 30) の結果は
    以下を満たす:
    - len(title) > 30 の場合: 結果は先頭30文字 + "..." と等しい
      （結果の長さは33文字）
    - len(title) <= 30 の場合: 結果は title と等しく "..." を含まない
    """

    @given(title=st.text())
    @settings(max_examples=100)
    def test_long_title_truncated_correctly(self, title):
        """30文字超のタイトルは先頭30文字+"..."に切り詰められること。

        **Validates: Requirements 2.2, 2.3**
        """
        result = ProgressDisplay.truncate_title(title, 30)

        if len(title) > 30:
            assert result == title[:30] + "..."
            assert len(result) == 33

    @given(title=st.text())
    @settings(max_examples=100)
    def test_short_title_unchanged(self, title):
        """30文字以下のタイトルはそのまま返され"..."を含まないこと。

        **Validates: Requirements 2.2, 2.3**
        """
        result = ProgressDisplay.truncate_title(title, 30)

        if len(title) <= 30:
            assert result == title
            assert "..." not in result


# Feature: 0005_progress-and-preview, Property 3: ETA算出の正確性
class TestFormatEtaProperty:
    """format_eta のプロパティテスト: ETA算出の正確性。

    For any 正の実数 elapsed、正の整数 completed、非負整数 remaining に対して、
    format_eta(elapsed, completed, remaining) が返す推定残り時間の秒数は
    ceil((elapsed / completed) * remaining) と等しい。
    """

    @given(
        elapsed=st.floats(min_value=0.001, max_value=10000.0),
        completed=st.integers(min_value=1, max_value=1000),
        remaining=st.integers(min_value=0, max_value=1000),
    )
    @settings(max_examples=100)
    def test_eta_seconds_matches_formula(self, elapsed: float, completed: int, remaining: int) -> None:
        """format_eta の返り値が ceil((elapsed/completed)*remaining) に基づく。

        **Validates: Requirements 6.1, 6.2**
        """
        result = ProgressDisplay.format_eta(elapsed, completed, remaining)
        eta_seconds = math.ceil((elapsed / completed) * remaining)

        if eta_seconds <= 0:
            assert result == "まもなく完了"
        elif eta_seconds < 60:
            assert result == f"残り約{eta_seconds}秒"
        else:
            minutes = eta_seconds // 60
            seconds = eta_seconds % 60
            assert result == f"残り約{minutes}分{seconds}秒"


# Feature: 0005_progress-and-preview, Property 2: 推定残り時間のフォーマット
class TestFormatDurationProperty:
    """format_duration のプロパティテスト。

    *For any* 正の整数 `seconds` に対して、`format_duration(seconds)` の結果は以下を満たす:
    - `seconds < 60` の場合: 結果は「{seconds}秒」形式と一致する
    - `seconds >= 60` の場合: 結果は「{seconds // 60}分{seconds % 60}秒」形式と一致する
    """

    @given(seconds=st.integers(min_value=0, max_value=100000))
    @settings(max_examples=100)
    def test_format_duration_matches_expected_format(self, seconds):
        """任意の非負整数に対して format_duration が正しい形式を返すこと。

        **Validates: Requirements 2.4, 2.5**
        """
        result = ProgressDisplay.format_duration(seconds)

        if seconds < 60:
            assert result == f"{seconds}秒"
        else:
            minutes = seconds // 60
            secs = seconds % 60
            assert result == f"{minutes}分{secs}秒"


# Feature: 0005_progress-and-preview, Property 4: 進捗行フォーマットの整合性
class TestProgressLineFormatProperty:
    """進捗行フォーマットの整合性プロパティテスト。

    *For any* PR情報（id: 正の整数、title: 任意の文字列）と進捗状態
    （current: 1〜M、total: M）に対して、`update()` が出力する文字列は
    `[{current}/{total}] PR #{id} {truncated_title}` のパターンに一致する。
    """

    @settings(max_examples=100)
    @given(
        pr_id=st.integers(min_value=1, max_value=99999),
        title=st.text(min_size=0, max_size=100),
        total=st.integers(min_value=1, max_value=100),
        data=st.data(),
    )
    def test_update_output_matches_expected_format(self, pr_id, title, total, data):
        """update() の出力が所定のフォーマットに一致すること。

        **Validates: Requirements 1.2, 2.1**
        """
        import io
        from unittest.mock import patch

        current = data.draw(st.integers(min_value=1, max_value=total), label="current")

        stream = io.StringIO()
        progress = ProgressDisplay(total=total, stream=stream)

        # time.time() をモックして決定的に動作させる
        # start_time=100.0, update時=110.0 (経過10秒)
        with patch("pr2m_export.progress.time.time", side_effect=[100.0, 110.0]):
            progress.start()

        # start() の出力をクリアして update() の出力のみキャプチャ
        stream.truncate(0)
        stream.seek(0)

        with patch("pr2m_export.progress.time.time", return_value=110.0):
            progress.update(current=current, pr_id=pr_id, pr_title=title)

        output = stream.getvalue()
        truncated_title = ProgressDisplay.truncate_title(title)

        # 出力が期待するプレフィックスで始まること
        expected_prefix = f"[{current}/{total}] PR #{pr_id} {truncated_title}"
        assert output.startswith(expected_prefix), (
            f"出力が期待するプレフィックスで始まっていません。\n  期待: {expected_prefix!r}\n  実際: {output!r}"
        )
