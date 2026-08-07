"""ProgressDisplay クラスのユニットテスト。"""

from __future__ import annotations

import io
from unittest.mock import patch

from pr2m_export.progress import ProgressDisplay


class TestProgressDisplayStart:
    """start() メソッドのテスト。"""

    def test_start_outputs_total_count(self) -> None:
        """start() が「対象PR: {total}件」を出力する。"""
        stream = io.StringIO()
        progress = ProgressDisplay(total=5, stream=stream)
        progress.start()

        assert stream.getvalue() == "対象PR: 5件\n"

    def test_start_outputs_to_given_stream(self) -> None:
        """start() が指定されたストリームに出力する。"""
        stream = io.StringIO()
        progress = ProgressDisplay(total=10, stream=stream)
        progress.start()

        assert "対象PR: 10件" in stream.getvalue()


class TestProgressDisplayUpdate:
    """update() メソッドのテスト。"""

    def test_update_first_item_shows_calculating(self) -> None:
        """1件目は「残り時間計算中」を表示する。"""
        stream = io.StringIO()
        progress = ProgressDisplay(total=3, stream=stream)

        with patch("pr2m_export.progress.time.time", return_value=100.0):
            progress.start()

        stream.truncate(0)
        stream.seek(0)

        with patch("pr2m_export.progress.time.time", return_value=101.0):
            progress.update(current=1, pr_id=42, pr_title="テストPR")

        output = stream.getvalue()
        assert "残り時間計算中" in output
        assert "[1/3]" in output
        assert "PR #42" in output

    def test_update_second_item_shows_eta(self) -> None:
        """2件目以降はETA表示を含む。"""
        stream = io.StringIO()
        progress = ProgressDisplay(total=4, stream=stream)

        with patch("pr2m_export.progress.time.time", return_value=100.0):
            progress.start()

        stream.truncate(0)
        stream.seek(0)

        # 2件目: elapsed=10s, completed=2, remaining=2
        # ETA = ceil((10/2)*2) = 10秒
        with patch("pr2m_export.progress.time.time", return_value=110.0):
            progress.update(current=2, pr_id=99, pr_title="二番目のPR")

        output = stream.getvalue()
        assert "[2/4]" in output
        assert "PR #99" in output
        assert "残り約10秒" in output

    def test_update_truncates_long_title(self) -> None:
        """長いタイトルが30文字に切り詰められる。"""
        stream = io.StringIO()
        progress = ProgressDisplay(total=2, stream=stream)

        with patch("pr2m_export.progress.time.time", return_value=100.0):
            progress.start()

        stream.truncate(0)
        stream.seek(0)

        long_title = "a" * 50
        with patch("pr2m_export.progress.time.time", return_value=101.0):
            progress.update(current=1, pr_id=1, pr_title=long_title)

        output = stream.getvalue()
        assert "a" * 30 + "..." in output


class TestProgressDisplayFinish:
    """finish() メソッドのテスト。"""

    def test_finish_outputs_duration(self) -> None:
        """finish() が「処理完了: X分Y秒」を出力する。"""
        stream = io.StringIO()
        progress = ProgressDisplay(total=5, stream=stream)

        with patch("pr2m_export.progress.time.time", return_value=100.0):
            progress.start()

        stream.truncate(0)
        stream.seek(0)

        # 経過95秒 → 1分35秒
        with patch("pr2m_export.progress.time.time", return_value=195.0):
            progress.finish()

        output = stream.getvalue()
        assert "処理完了: 1分35秒" in output

    def test_finish_under_60_seconds(self) -> None:
        """60秒未満の場合「X秒」形式で出力する。"""
        stream = io.StringIO()
        progress = ProgressDisplay(total=2, stream=stream)

        with patch("pr2m_export.progress.time.time", return_value=100.0):
            progress.start()

        stream.truncate(0)
        stream.seek(0)

        with patch("pr2m_export.progress.time.time", return_value=130.0):
            progress.finish()

        output = stream.getvalue()
        assert "処理完了: 30秒" in output


class TestProgressDisplayEtaZero:
    """ETA 0秒以下で「まもなく完了」表示のテスト。"""

    def test_eta_zero_shows_almost_done(self) -> None:
        """推定残り時間が0以下の場合「まもなく完了」を表示する。"""
        stream = io.StringIO()
        progress = ProgressDisplay(total=3, stream=stream)

        with patch("pr2m_export.progress.time.time", return_value=100.0):
            progress.start()

        stream.truncate(0)
        stream.seek(0)

        # current=3 (最後), remaining = 3-3 = 0
        # ETA = ceil((elapsed/3)*0) = 0 → まもなく完了
        with patch("pr2m_export.progress.time.time", return_value=110.0):
            progress.update(current=3, pr_id=5, pr_title="最後のPR")

        output = stream.getvalue()
        assert "まもなく完了" in output


class TestTruncateTitle:
    """truncate_title() 静的メソッドのテスト。"""

    def test_short_title_unchanged(self) -> None:
        """30文字以下のタイトルはそのまま返す。"""
        title = "短いタイトル"
        assert ProgressDisplay.truncate_title(title) == title

    def test_exactly_30_chars_unchanged(self) -> None:
        """ちょうど30文字のタイトルはそのまま返す。"""
        title = "a" * 30
        assert ProgressDisplay.truncate_title(title) == title

    def test_long_title_truncated(self) -> None:
        """30文字を超えるタイトルは切り詰められ「...」が付与される。"""
        title = "a" * 40
        result = ProgressDisplay.truncate_title(title)
        assert result == "a" * 30 + "..."
        assert len(result) == 33

    def test_unicode_title_truncation(self) -> None:
        """Unicode文字でも正しく30文字で切り詰める。"""
        title = "あ" * 35
        result = ProgressDisplay.truncate_title(title)
        assert result == "あ" * 30 + "..."


class TestFormatEta:
    """format_eta() 静的メソッドのテスト。"""

    def test_eta_under_60_seconds(self) -> None:
        """60秒未満の場合「残り約X秒」。"""
        # elapsed=10, completed=2, remaining=3
        # eta = ceil((10/2)*3) = ceil(15) = 15
        result = ProgressDisplay.format_eta(10.0, 2, 3)
        assert result == "残り約15秒"

    def test_eta_over_60_seconds(self) -> None:
        """60秒以上の場合「残り約X分Y秒」。"""
        # elapsed=30, completed=1, remaining=5
        # eta = ceil((30/1)*5) = ceil(150) = 150 → 2分30秒
        result = ProgressDisplay.format_eta(30.0, 1, 5)
        assert result == "残り約2分30秒"

    def test_eta_zero_remaining(self) -> None:
        """残り0件の場合「まもなく完了」。"""
        result = ProgressDisplay.format_eta(10.0, 5, 0)
        assert result == "まもなく完了"


class TestFormatDuration:
    """format_duration() 静的メソッドのテスト。"""

    def test_under_60_seconds(self) -> None:
        """60秒未満は「X秒」形式。"""
        assert ProgressDisplay.format_duration(45) == "45秒"

    def test_exactly_60_seconds(self) -> None:
        """ちょうど60秒は「1分0秒」形式。"""
        assert ProgressDisplay.format_duration(60) == "1分0秒"

    def test_over_60_seconds(self) -> None:
        """60秒以上は「X分Y秒」形式。"""
        assert ProgressDisplay.format_duration(95) == "1分35秒"

    def test_zero_seconds(self) -> None:
        """0秒は「0秒」。"""
        assert ProgressDisplay.format_duration(0) == "0秒"
