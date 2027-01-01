"""Markdown生成・出力モジュール。PR情報をMarkdownファイルとして書き出す。"""

from __future__ import annotations

import os
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Optional


class MarkdownWriter:
    """PR情報からMarkdownを生成しファイルに書き出すクラス。"""

    def __init__(
        self,
        output_dir: str = "output",
        max_mb: Optional[float] = None,
        stop_threshold_mb: Optional[float] = None,
        overwrite: bool = False,
    ) -> None:
        """MarkdownWriterを初期化する。

        Args:
            output_dir: 出力先ディレクトリ
            max_mb: 1ファイルあたりの最大サイズ（MB）
            stop_threshold_mb: 実行全体の累計出力上限（MB）
            overwrite: 既存ファイル上書きフラグ
        """
        self._output_dir = output_dir
        self._max_mb = max_mb
        self._stop_threshold_mb = stop_threshold_mb
        self._overwrite = overwrite
        self._suffix: Optional[str] = None
        # 直近の write() で実際に収録したPR数（累計上限で打ち切った場合に全件と異なる）
        self.exported_pr_count = 0

    def write(self, repo_name: str, pull_requests: list[dict[str, Any]]) -> list[str]:
        """PR情報をMarkdownファイルとして出力する。

        Args:
            repo_name: リポジトリ名（ファイル名に使用）
            pull_requests: PR情報辞書のリスト

        Returns:
            出力されたファイルパスのリスト
        """
        self.exported_pr_count = 0
        if not pull_requests:
            print("PR情報が0件のため、ファイルは生成されません。")
            return []

        # 出力ディレクトリを自動作成
        self._ensure_output_dir()

        # ファイル名のベース部分を生成（安全な文字に置換）
        safe_name = self._sanitize_filename(repo_name)
        base_name = f"{safe_name}_PRs"

        # Suffix を事前に決定（overwrite=False かつ既存ファイルがある場合）
        if not self._overwrite:
            first_file = Path(self._output_dir) / f"{base_name}.md"
            if first_file.exists():
                self._suffix = self._generate_suffix()

        # Suffix 付きのベース名を構築
        if self._suffix:
            base_name_with_suffix = f"{base_name}{self._suffix}"
        else:
            base_name_with_suffix = base_name

        # ヘッダーを生成
        header = f"# {repo_name} Pull Requests\n"

        # ファイル分割ロジック
        output_files: list[str] = []
        file_index = 1
        current_content = header
        total_bytes_written = 0
        max_bytes = int(self._max_mb * 1024 * 1024) if self._max_mb else None
        stop_bytes = int(self._stop_threshold_mb * 1024 * 1024) if self._stop_threshold_mb else None

        for pr in pull_requests:
            # 累計出力制限チェック（次のPR処理前に確認）
            if stop_bytes is not None and total_bytes_written >= stop_bytes:
                break

            pr_markdown = self._format_pr(pr)
            pr_bytes = len(pr_markdown.encode("utf-8"))

            # ファイルサイズ制限チェック
            if max_bytes is not None:
                current_bytes = len(current_content.encode("utf-8"))
                # ヘッダーのみの場合は最初のPRなので無条件に追加
                if current_content != header and current_bytes + pr_bytes > max_bytes:
                    # 現在の内容をファイルに書き出し
                    file_path = self._write_file(base_name_with_suffix, file_index, current_content)
                    output_files.append(file_path)
                    total_bytes_written += len(current_content.encode("utf-8"))

                    # 累計出力制限の再チェック
                    if stop_bytes is not None and total_bytes_written >= stop_bytes:
                        # 書き出し済み内容を末尾で二重に書かないようリセットする
                        current_content = header
                        break

                    # 次のファイルへ
                    file_index += 1
                    current_content = header

            current_content += pr_markdown
            self.exported_pr_count += 1

        # 残りの内容を書き出し
        if current_content != header:
            file_path = self._write_file(base_name_with_suffix, file_index, current_content)
            output_files.append(file_path)

        return output_files

    def _format_pr(self, pr: dict[str, Any]) -> str:
        """単一PRのMarkdown文字列を生成する。

        Args:
            pr: PR情報辞書

        Returns:
            Markdown形式の文字列
        """
        lines: list[str] = []

        # セパレータとPRヘッダー
        lines.append("\n---\n")
        lines.append(f"## PR #{pr['id']}: {pr['title']}\n")
        lines.append("")
        lines.append(f"- **ステータス:** {pr['state']}")
        lines.append(f"- **作成者:** {pr['author']}")
        lines.append(f"- **作成日:** {pr['created_date']}")
        lines.append("")

        # 説明
        lines.append("### 説明\n")
        description = pr.get("description") or ""
        lines.append(description)
        lines.append("")

        # コメント
        comments = pr.get("comments", [])
        if comments:
            lines.append("### コメント\n")
            for comment in comments:
                lines.append(f"#### {comment['author']} ({comment['created_date']})\n")
                lines.append(comment["text"])
                lines.append("")

        # レビューコメント
        review_comments = pr.get("review_comments", [])
        if review_comments:
            lines.append("### レビューコメント\n")
            for rc in review_comments:
                lines.append(f"#### {rc['file_path']}:{rc['line']} - {rc['author']} ({rc['created_date']})\n")
                lines.append(rc["text"])
                lines.append("")

        # 差分
        diff = pr.get("diff") or ""
        if diff:
            lines.append("### 差分\n")
            lines.append("```diff")
            lines.append(diff)
            lines.append("```")
            lines.append("")

        return "\n".join(lines)

    def _resolve_filename(self, base_name: str, index: int) -> Path:
        """出力ファイル名を解決する。

        分割時はインデックス付与（2番目以降に _2, _3 ...）。

        Args:
            base_name: ベースファイル名（Suffix含む）
            index: ファイルインデックス（1始まり）

        Returns:
            解決されたファイルパス
        """
        if index == 1:
            filename = f"{base_name}.md"
        else:
            filename = f"{base_name}_{index}.md"
        return Path(self._output_dir) / filename

    def _generate_suffix(self) -> str:
        """タイムスタンプ Suffix を生成する（形式: _YYMMDD_HHMMSS）。

        Returns:
            タイムスタンプ文字列（例: _260503_160502）
        """
        now = datetime.now()
        return now.strftime("_%y%m%d_%H%M%S")

    def _sanitize_filename(self, name: str) -> str:
        """ファイル名に使用できない文字を安全な文字（_）に置換する。

        Args:
            name: 元のファイル名

        Returns:
            安全な文字に置換されたファイル名
        """
        # Windowsで使用できない文字: \ / : * ? " < > |
        return re.sub(r'[\\/:*?"<>|]', "_", name)

    def _ensure_output_dir(self) -> None:
        """出力ディレクトリを作成する。存在しない場合は自動作成する。

        Raises:
            SystemExit: ディレクトリ作成に失敗した場合
        """
        try:
            os.makedirs(self._output_dir, exist_ok=True)
        except OSError as e:
            print(
                f"[エラー] 出力ディレクトリの作成に失敗しました\n"
                f"  現象: ディレクトリ '{self._output_dir}' を作成できません\n"
                f"  原因: {e}\n"
                f"  対処: 出力先パスのアクセス権限を確認してください",
                file=sys.stderr,
            )
            raise SystemExit(1)

    def _write_file(self, base_name: str, index: int, content: str) -> str:
        """コンテンツをファイルに書き出す。

        Args:
            base_name: ベースファイル名
            index: ファイルインデックス
            content: 書き出す内容

        Returns:
            出力されたファイルパスの文字列

        Raises:
            SystemExit: ファイル書き込みに失敗した場合
        """
        file_path = self._resolve_filename(base_name, index)
        try:
            file_path.write_text(content, encoding="utf-8")
        except OSError as e:
            print(
                f"[エラー] ファイルの書き込みに失敗しました\n"
                f"  現象: '{file_path}' に書き込めません\n"
                f"  原因: {e}\n"
                f"  対処: ディスク容量とアクセス権限を確認してください",
                file=sys.stderr,
            )
            raise SystemExit(1)
        return str(file_path)
