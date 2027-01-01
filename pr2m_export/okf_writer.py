"""OKF v0.3 バンドル生成・出力モジュール。

既定の結合Markdown形式（markdown_writer.py）とは別に、PRごとに1ファイルの
概念文書と束ルート index.md からなる Open Knowledge Format (OKF) v0.3
バンドルを書き出す。対応表は docs/okf-mapping.md を参照。
"""

from __future__ import annotations

import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import yaml

from pr2m_export.markdown_writer import MarkdownWriter

# PR状態の正規化表。プロバイダ間の表記ゆれ（GitHub小文字 / Bitbucket DC大文字）を
# OKF側の x-pr2m-state では小文字の共通語彙にそろえる。
_STATE_NORMALIZATION = {
    "open": "open",
    "merged": "merged",
    "closed": "closed",
    "declined": "declined",
}

# sources[].last_modified に載せてよい RFC 3339 形式（date-time または full-date）
_RFC3339_RE = re.compile(r"^\d{4}-\d{2}-\d{2}([Tt]\d{2}:\d{2}(:\d{2}(\.\d+)?)?([Zz]|[+-]\d{2}:\d{2})?)?$")

_DESCRIPTION_MAX_LENGTH = 200

# YAML 1.2 コアスキーマで文字列以外（null / bool / int / float）に解決される表記。
# PyYAML（YAML 1.1系の型判定）では引用符なしで出るもの（例: "08", "1e3", "0o17"）が
# あるため、OKFのYAML 1.2読取側で型が変わらないよう明示的に引用する。
_YAML12_NON_STRING_RE = re.compile(
    r"^(?:"
    r"~|null|Null|NULL"
    r"|true|True|TRUE|false|False|FALSE"
    r"|[-+]?[0-9]+"
    r"|0o[0-7]+"
    r"|0x[0-9a-fA-F]+"
    r"|[-+]?(?:[0-9]+\.[0-9]*|\.[0-9]+|[0-9]+)(?:[eE][-+]?[0-9]+)"
    r"|[-+]?(?:[0-9]+\.[0-9]*|\.[0-9]+)"
    r"|[-+]?\.(?:inf|Inf|INF)"
    r"|\.(?:nan|NaN|NAN)"
    r")$"
)


class _OkfYamlDumper(yaml.SafeDumper):
    """フロントマター用YAMLダンパー。文字列の型がYAML 1.2でも保たれるようにする。"""


def _represent_str(dumper: yaml.SafeDumper, data: str) -> yaml.Node:
    """文字列を表現する。YAML 1.2で数値等になる表記には引用符を付ける。"""
    style = "'" if _YAML12_NON_STRING_RE.match(data) else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", data, style=style)


_OkfYamlDumper.add_representer(str, _represent_str)


def normalize_state(state: Any) -> str:
    """PR状態を共通語彙（open / merged / closed / declined）に正規化する。

    未知の値は小文字化してそのまま返す（情報を落とさない）。
    """
    value = str(state or "").strip().lower()
    return _STATE_NORMALIZATION.get(value, value)


def summarize_description(description: Any) -> str:
    """PR説明から1行の要約を作る（OKF description / index.md 用）。

    最初の非空行を取り、空白を畳み、長すぎる場合は切り詰める。
    """
    text = str(description or "")
    for line in text.splitlines():
        collapsed = " ".join(line.split())
        if collapsed:
            if len(collapsed) > _DESCRIPTION_MAX_LENGTH:
                return collapsed[: _DESCRIPTION_MAX_LENGTH - 1].rstrip() + "…"
            return collapsed
    return ""


class OkfWriter:
    """PR情報を OKF v0.3 バンドルとして書き出すクラス。

    バンドルは出力先ディレクトリ配下の専用サブディレクトリ
    ``{リポジトリ名}_PRs_okf/`` に作る（index.md の予約名と、既存ファイル
    上書き禁止時のタイムスタンプSuffixの意味を両立させるため）。
    """

    def __init__(
        self,
        output_dir: str = "output",
        stop_threshold_mb: Optional[float] = None,
        overwrite: bool = False,
        generated_at: Optional[str] = None,
    ) -> None:
        """OkfWriterを初期化する。

        Args:
            output_dir: 出力先ディレクトリ（バンドル用サブディレクトリの親）
            stop_threshold_mb: 概念文書の累計出力上限（MB）。超過前に打ち切る
            overwrite: 既存バンドルへの上書きを許可するか
            generated_at: generated.at に書く RFC 3339 日時（省略時は現在時刻UTC）
        """
        self._output_dir = output_dir
        self._stop_threshold_mb = stop_threshold_mb
        self._overwrite = overwrite
        self._generated_at = generated_at
        # 直近の write() で実際に収録したPR数（累計上限で打ち切った場合に全件と異なる）
        self.exported_pr_count = 0

    def write(self, repo_name: str, pull_requests: list[dict[str, Any]]) -> list[str]:
        """PR情報を OKF v0.3 バンドルとして出力する。

        Args:
            repo_name: リポジトリ名（バンドル名・index.md の title に使用）
            pull_requests: PR情報辞書のリスト

        Returns:
            出力されたファイルパスのリスト（index.md が先頭）
        """
        self.exported_pr_count = 0
        if not pull_requests:
            print("PR情報が0件のため、ファイルは生成されません。")
            return []

        generated_at = self._generated_at or self._now_rfc3339()
        bundle_dir = self._resolve_bundle_dir(repo_name)
        self._ensure_dir(bundle_dir)

        stop_bytes = int(self._stop_threshold_mb * 1024 * 1024) if self._stop_threshold_mb else None
        total_bytes_written = 0
        entries: list[tuple[str, dict[str, Any]]] = []
        seen_filenames: dict[str, int] = {}

        for pr in pull_requests:
            # 累計出力制限チェック（従来形式と同じく次のPR処理前に確認）
            if stop_bytes is not None and total_bytes_written >= stop_bytes:
                break

            filename = self._concept_filename(pr, seen_filenames)
            document = self.format_pr_document(pr, repo_name=repo_name, generated_at=generated_at)
            self._write_text(bundle_dir / filename, document)
            total_bytes_written += len(document.encode("utf-8"))
            entries.append((filename, pr))
            self.exported_pr_count += 1

        index_path = bundle_dir / "index.md"
        self._write_text(index_path, self._index_document(repo_name, entries))

        return [str(index_path)] + [str(bundle_dir / filename) for filename, _ in entries]

    def format_pr_document(
        self,
        pr: dict[str, Any],
        repo_name: str = "",
        generated_at: Optional[str] = None,
    ) -> str:
        """単一PRの OKF 概念文書（フロントマター＋本文）を生成する。

        プレビューモードでも使うため公開メソッドとする。
        """
        at = generated_at or self._generated_at or self._now_rfc3339()
        frontmatter = self._frontmatter(pr, repo_name, at)
        body = self._body(pr)
        return self._dump_frontmatter(frontmatter) + "\n" + body

    def _frontmatter(self, pr: dict[str, Any], repo_name: str, generated_at: str) -> dict[str, Any]:
        """概念文書のフロントマター辞書を構築する。空の任意項目は省略する。"""
        title = str(pr.get("title") or "")
        url = str(pr.get("url") or pr.get("html_url") or "")
        updated_date = str(pr.get("updated_date") or "")

        frontmatter: dict[str, Any] = {"type": "Pull Request"}
        if title:
            frontmatter["title"] = title
        description = summarize_description(pr.get("description"))
        if description:
            frontmatter["description"] = description
        if url:
            frontmatter["resource"] = url
        tags = self._tags(pr.get("labels"))
        if tags:
            frontmatter["tags"] = tags
        if url:
            source: dict[str, Any] = {"id": f"pr-{pr.get('id', '')}", "resource": url}
            if title:
                source["title"] = title
            if updated_date and _RFC3339_RE.match(updated_date):
                source["last_modified"] = updated_date
            frontmatter["sources"] = [source]
        frontmatter["generated"] = {"by": "process:pr2m-export", "at": generated_at}

        # x-pr2m-* 拡張キー。OKFの status（知識のライフサイクル）とPR状態を
        # 混同しないため、PR状態はこちらに正規化して置く。
        if pr.get("id") is not None:
            frontmatter["x-pr2m-number"] = pr["id"]
        state = normalize_state(pr.get("state"))
        if state:
            frontmatter["x-pr2m-state"] = state
        if pr.get("author"):
            frontmatter["x-pr2m-author"] = str(pr["author"])
        if pr.get("created_date"):
            frontmatter["x-pr2m-created-at"] = str(pr["created_date"])
        if updated_date:
            frontmatter["x-pr2m-updated-at"] = updated_date
        if pr.get("merged_date"):
            frontmatter["x-pr2m-merged-at"] = str(pr["merged_date"])
        repository = str(pr.get("repository") or repo_name or "")
        if repository:
            frontmatter["x-pr2m-repository"] = repository
        if pr.get("provider"):
            frontmatter["x-pr2m-provider"] = str(pr["provider"])
        return frontmatter

    def _body(self, pr: dict[str, Any]) -> str:
        """概念文書の本文を生成する。従来形式のPR整形を再利用する。"""
        body_pr = dict(pr)
        body_pr.setdefault("id", 0)
        body_pr.setdefault("title", "")
        body_pr.setdefault("author", "")
        body_pr.setdefault("created_date", "")
        # 本文のステータス表記もフロントマターと同じ正規化語彙にそろえる
        body_pr["state"] = normalize_state(pr.get("state"))

        body = MarkdownWriter()._format_pr(body_pr)
        # 従来形式のPR間セパレータは単一概念文書では不要
        body = body.lstrip("\n")
        if body.startswith("---\n"):
            body = body[len("---\n") :].lstrip("\n")

        url = str(pr.get("url") or pr.get("html_url") or "")
        if url:
            created_line = f"- **作成日:** {body_pr['created_date']}\n"
            if created_line in body:
                body = body.replace(created_line, created_line + f"- **URL:** {url}\n", 1)
        if not body.endswith("\n"):
            body += "\n"
        return body

    def _index_document(self, repo_name: str, entries: list[tuple[str, dict[str, Any]]]) -> str:
        """束ルート index.md（バンドルメタデータ＋相対リンク一覧）を生成する。"""
        frontmatter = {
            "okf_version": "0.3",
            "title": f"{repo_name} Pull Requests",
            "description": f"{repo_name} のプルリクエスト {len(entries)} 件を収録した OKF v0.3 バンドル。",
        }
        lines = ["# Pull Requests", ""]
        for filename, pr in entries:
            title = str(pr.get("title") or "")
            label = f"PR #{pr.get('id', '')}: {title}" if title else f"PR #{pr.get('id', '')}"
            label = label.replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]")
            entry = f"* [{label}]({filename})"
            description = summarize_description(pr.get("description"))
            if description:
                entry += f" - {description}"
            lines.append(entry)
        return self._dump_frontmatter(frontmatter) + "\n" + "\n".join(lines) + "\n"

    def _concept_filename(self, pr: dict[str, Any], seen: dict[str, int]) -> str:
        """PR概念文書のファイル名を決める。予約名 index.md / log.md は避ける。"""
        safe_id = re.sub(r"[^0-9A-Za-z_-]", "-", str(pr.get("id", "unknown")))
        base = f"pr-{safe_id}"
        count = seen.get(base, 0) + 1
        seen[base] = count
        if count == 1:
            return f"{base}.md"
        return f"{base}-{count}.md"

    def _resolve_bundle_dir(self, repo_name: str) -> Path:
        """バンドル用サブディレクトリを解決する。

        overwrite=False で同名バンドルが既にある場合は、従来形式と同じ
        タイムスタンプSuffixを付けた別バンドルにする。
        """
        safe_name = MarkdownWriter()._sanitize_filename(repo_name)
        bundle_dir = Path(self._output_dir) / f"{safe_name}_PRs_okf"
        if self._overwrite or not bundle_dir.exists():
            return bundle_dir
        suffix = datetime.now().strftime("_%y%m%d_%H%M%S")
        candidate = Path(self._output_dir) / f"{safe_name}_PRs_okf{suffix}"
        counter = 2
        while candidate.exists():
            candidate = Path(self._output_dir) / f"{safe_name}_PRs_okf{suffix}_{counter}"
            counter += 1
        return candidate

    @staticmethod
    def _tags(labels: Any) -> list[str]:
        """ラベル一覧を tags 用に整える（空要素除去・重複除去・順序保持）。"""
        tags: list[str] = []
        if isinstance(labels, (list, tuple)):
            for label in labels:
                value = str(label or "").strip()
                if value and value not in tags:
                    tags.append(value)
        return tags

    @staticmethod
    def _dump_frontmatter(frontmatter: dict[str, Any]) -> str:
        """フロントマター辞書を YAML ブロック文字列にする。"""
        dumped = yaml.dump(
            frontmatter,
            Dumper=_OkfYamlDumper,
            allow_unicode=True,
            sort_keys=False,
            default_flow_style=False,
            width=1000000,
        )
        return f"---\n{dumped}---\n"

    @staticmethod
    def _now_rfc3339() -> str:
        """現在時刻を RFC 3339（UTC、秒精度）で返す。"""
        return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    def _ensure_dir(self, path: Path) -> None:
        """ディレクトリを作成する。失敗時は従来形式と同じ形式でエラー終了する。"""
        try:
            os.makedirs(path, exist_ok=True)
        except OSError as e:
            print(
                f"[エラー] 出力ディレクトリの作成に失敗しました\n"
                f"  現象: ディレクトリ '{path}' を作成できません\n"
                f"  原因: {e}\n"
                f"  対処: 出力先パスのアクセス権限を確認してください",
                file=sys.stderr,
            )
            raise SystemExit(1)

    def _write_text(self, file_path: Path, content: str) -> None:
        """コンテンツをファイルに書き出す。失敗時はエラー終了する。"""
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
