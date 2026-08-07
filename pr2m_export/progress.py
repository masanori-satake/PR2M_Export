"""PR詳細取得ループの進捗表示を管理するモジュール。"""

from __future__ import annotations

import math
import sys
import time
from typing import TextIO


class ProgressDisplay:
    """PR詳細取得ループの進捗表示を管理するクラス。"""

    def __init__(self, total: int, stream: TextIO = sys.stderr) -> None:
        """初期化。

        Args:
            total: 処理対象の総PR件数
            stream: 出力先ストリーム（デフォルト: stderr）
        """
        self._total = total
        self._stream = stream
        self._start_time: float = 0.0

    def start(self) -> None:
        """ループ開始メッセージを出力する。

        出力: 「対象PR: {total}件」
        """
        self._start_time = time.time()
        print(f"対象PR: {self._total}件", file=self._stream)

    def update(self, current: int, pr_id: int, pr_title: str) -> None:
        """1件のPR処理完了時に進捗行を出力する。

        Args:
            current: 現在の処理済み件数（1始まり）
            pr_id: PR番号
            pr_title: PRタイトル
        """
        truncated = self.truncate_title(pr_title)

        if current == 1:
            eta_str = "残り時間計算中"
        else:
            elapsed = time.time() - self._start_time
            remaining = self._total - current
            eta_str = self.format_eta(elapsed, current, remaining)

        line = f"[{current}/{self._total}] PR #{pr_id} {truncated} ... {eta_str}"
        print(line, file=self._stream)

    def finish(self) -> None:
        """ループ完了メッセージを出力する。

        出力: 「処理完了: X分Y秒」
        """
        elapsed = time.time() - self._start_time
        duration_str = self.format_duration(int(elapsed))
        print(f"処理完了: {duration_str}", file=self._stream)

    @staticmethod
    def truncate_title(title: str, max_len: int = 30) -> str:
        """タイトルを指定文字数で切り詰める。

        Unicode文字単位で数え、超過時は「...」を付与する。
        max_len 文字以下の場合はそのまま返す。

        Args:
            title: PRタイトル
            max_len: 最大文字数（デフォルト: 30）

        Returns:
            切り詰め済みタイトル文字列
        """
        if len(title) <= max_len:
            return title
        return title[:max_len] + "..."

    @staticmethod
    def format_eta(elapsed: float, completed: int, remaining: int) -> str:
        """推定残り時間を文字列に変換する。

        算出式: ceil((elapsed / completed) * remaining)

        Args:
            elapsed: 経過時間（秒）
            completed: 処理済み件数
            remaining: 残り件数

        Returns:
            推定残り時間の文字列表現
        """
        eta_seconds = math.ceil((elapsed / completed) * remaining)

        if eta_seconds <= 0:
            return "まもなく完了"

        if eta_seconds < 60:
            return f"残り約{eta_seconds}秒"

        minutes = eta_seconds // 60
        seconds = eta_seconds % 60
        return f"残り約{minutes}分{seconds}秒"

    @staticmethod
    def format_duration(seconds: int) -> str:
        """秒数を「X分Y秒」形式に変換する。

        Args:
            seconds: 秒数

        Returns:
            フォーマット済み文字列
        """
        if seconds < 60:
            return f"{seconds}秒"

        minutes = seconds // 60
        secs = seconds % 60
        return f"{minutes}分{secs}秒"
