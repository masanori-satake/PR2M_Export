"""GitHub プロバイダ。REST API v3 を使用してPR情報を取得する。"""

from __future__ import annotations

import re
import sys
import time
from typing import Any, Optional

import requests

from pr2m_export.http_client import HttpClient
from pr2m_export.providers.base import BaseProvider


class GitHubProvider(BaseProvider):
    """GitHub（github.com）用プロバイダ。

    GitHub REST API v3 を使用してPR情報を取得する。
    Link ヘッダーによるページネーション、Rate Limit 対応を含む。
    """

    # ステータスマッピング定数
    # merged: API には state=closed で問い合わせ、merged_at で判定
    # open: API には state=open で問い合わせ
    # closed: API には state=closed で問い合わせ、merged_at==null で判定
    _STATE_MAP = {
        "merged": "closed",
        "open": "open",
        "closed": "closed",
    }

    # OKF の x-pr2m-provider 等に使うプロバイダ識別名
    _provider_name = "github"

    def __init__(
        self,
        http_client: HttpClient,
        base_url: str,
        repo: str,
        state: str = "merged",
        pr_ids: Optional[list[int]] = None,
    ) -> None:
        """GitHubプロバイダを初期化する。

        Args:
            http_client: HTTP通信クライアント
            base_url: GitHub API ベースURL（例: https://api.github.com）
            repo: リポジトリパス（{owner}/{repo} 形式）
            state: 取得対象PRステータス（merged, open, closed）
            pr_ids: 取得対象PR番号リスト（省略時は全PR）

        Raises:
            SystemExit: repo が {owner}/{repo} 形式でない場合
        """
        self._http_client = http_client
        self._base_url = base_url.rstrip("/")
        self._repo = self._validate_repo(repo)
        self._state = state.lower()
        self._pr_ids = pr_ids

    def _validate_repo(self, repo: str) -> str:
        """リポジトリパスを検証する。

        {owner}/{repo} 形式（スラッシュで区切られた2つの非空文字列）
        であることを確認する。不正な場合は「現象・原因・対処方法」形式の
        エラーメッセージを表示して終了する。

        Args:
            repo: 検証対象のリポジトリパス文字列

        Returns:
            正規化されたリポジトリパス

        Raises:
            SystemExit: 形式が不正な場合
        """
        stripped = repo.strip("/")
        parts = stripped.split("/")
        if len(parts) != 2 or not parts[0] or not parts[1]:
            print(
                "[エラー] リポジトリパスの形式が不正です\n"
                "  現象: リポジトリパスの形式が不正です\n"
                "  原因: {owner}/{repo} 形式で指定する必要が"
                f"あります（入力値: {repo}）\n"
                "  対処: --repo オプションの値を"
                " owner/repo 形式に修正してください",
                file=sys.stderr,
            )
            raise SystemExit(1)
        return stripped

    def _map_status(self, state: str, merged_at: Optional[str]) -> str:
        """GitHub API の state/merged_at を共通ステータスに変換する。

        Args:
            state: GitHub API の state フィールド
                ("open" or "closed")
            merged_at: マージ日時（null の場合はマージされていない）

        Returns:
            共通ステータス語彙 ("open", "merged", "closed")
        """
        if state == "open":
            return "open"
        # state == "closed" の場合
        if merged_at is not None:
            return "merged"
        return "closed"

    # ------------------------------------------------------------------
    # 以下は後続タスクで実装する抽象メソッド・プライベートメソッドのスタブ
    # ------------------------------------------------------------------

    def list_pull_requests(self) -> list[dict[str, Any]]:
        """PR一覧を取得する。

        ステータスフィルタとページネーションを処理する。
        pr_ids が指定されている場合は個別取得、
        それ以外は _paginate で全件取得後にステータスフィルタリングする。

        Returns:
            正規化されたPR情報辞書のリスト
        """
        # pr_ids が指定されている場合は個別取得
        if self._pr_ids:
            return [self.get_pull_request_detail(pr_id) for pr_id in self._pr_ids]

        # API state パラメータを決定
        api_state = self._STATE_MAP[self._state]
        url = f"{self._base_url}/repos/{self._repo}/pulls"
        params = {"state": api_state}

        # ページネーション付きで全件取得
        raw_items = self._paginate(url, params=params)

        # _extract_pr_info で正規化
        prs = [self._extract_pr_info(item) for item in raw_items]

        # merged/closed フィルタリング
        if self._state == "merged":
            prs = [pr for pr in prs if pr["state"] == "merged"]
        elif self._state == "closed":
            prs = [pr for pr in prs if pr["state"] == "closed"]

        return prs

    def get_pull_request_detail(self, pr_id: int) -> dict[str, Any]:
        """特定PRの詳細情報を取得する。

        Args:
            pr_id: PR番号

        Returns:
            正規化されたPR情報辞書
        """
        url = f"{self._base_url}/repos/{self._repo}/pulls/{pr_id}"
        raw = self._http_client.get(url)
        return self._extract_pr_info(raw)

    def get_comments(self, pr_id: int) -> list[dict[str, Any]]:
        """特定PRのコメント一覧を取得する（Issue Comments API使用）。

        Args:
            pr_id: PR番号

        Returns:
            正規化されたコメント情報辞書リスト
        """
        url = f"{self._base_url}/repos/{self._repo}/issues/{pr_id}/comments"
        raw_items = self._paginate(url)
        return [self._extract_comment(item) for item in raw_items]

    def get_review_comments(self, pr_id: int) -> list[dict[str, Any]]:
        """特定PRのレビューコメント一覧を取得する。

        Args:
            pr_id: PR番号

        Returns:
            正規化されたレビューコメント情報辞書リスト
        """
        url = f"{self._base_url}/repos/{self._repo}/pulls/{pr_id}/comments"
        raw_items = self._paginate(url)
        return [self._extract_review_comment(item) for item in raw_items]

    def get_diff(self, pr_id: int) -> str:
        """特定PRの差分情報を取得する。

        Accept: application/vnd.github.diff ヘッダーを付与して
        差分テキストを取得する。

        Args:
            pr_id: PR番号

        Returns:
            差分情報のテキスト文字列
        """
        url = f"{self._base_url}/repos/{self._repo}/pulls/{pr_id}"
        headers = {"Accept": "application/vnd.github.diff"}
        return self._http_client.get_text(url, headers=headers)

    def _paginate(self, url: str, params: Optional[dict] = None) -> list[dict]:
        """Link ヘッダーベースのページネーションで全データを取得する。

        Link ヘッダーの rel="next" URL で次ページを判定する。
        Rate Limit 検出時は自動待機・リトライする。

        Args:
            url: 最初のリクエストURL
            params: クエリパラメータ
        """
        all_items: list[dict] = []
        request_params = dict(params) if params else {}
        request_params.setdefault("per_page", 100)
        next_url: Optional[str] = url

        while next_url:
            response = self._http_client.get_response(next_url, params=request_params)
            # Rate Limit チェック
            if response.status_code == 403:
                if response.headers.get("X-RateLimit-Remaining") == "0":
                    self._handle_rate_limit(response)
                    continue  # リトライ
            items = response.json()
            all_items.extend(items)
            # Link ヘッダーから次ページURL抽出
            link_header = response.headers.get("Link", "")
            next_url = self._parse_link_header(link_header)
            request_params = {}  # 次ページURLにはパラメータが含まれている
        return all_items

    def _parse_link_header(self, link_header: str) -> Optional[str]:
        """Link ヘッダーから rel="next" の URL を抽出する。

        Args:
            link_header: Link ヘッダー値

        Returns:
            次ページURL。存在しない場合は None
        """
        if not link_header:
            return None
        match = re.search(r'<([^>]+)>;\s*rel="next"', link_header)
        return match.group(1) if match else None

    def _handle_rate_limit(self, response: requests.Response) -> None:
        """Rate Limit 検出時に待機する。

        X-RateLimit-Reset ヘッダーの UNIX タイムスタンプまで待機し、
        待機開始メッセージを stderr に出力する。

        Args:
            response: 403レスポンスオブジェクト
        """
        reset_timestamp = int(response.headers.get("X-RateLimit-Reset", "0"))
        wait_seconds = max(0, reset_timestamp - int(time.time())) + 1
        print(
            f"[情報] GitHub API Rate Limit に到達しました。{wait_seconds}秒間待機します...",
            file=sys.stderr,
        )
        time.sleep(wait_seconds)

    def _extract_pr_info(self, raw: dict[str, Any]) -> dict[str, Any]:
        """APIレスポンスからPR情報を抽出し、共通ステータス語彙に変換する。

        Args:
            raw: GitHub API のPRレスポンス辞書

        Returns:
            正規化されたPR情報辞書
        """
        user = raw.get("user") or {}
        return {
            "id": raw["number"],
            "title": raw["title"],
            "description": raw.get("body") or "",
            "state": self._map_status(raw["state"], raw.get("merged_at")),
            "author": user.get("login", ""),
            "created_date": raw["created_at"],
            # 以下は OKF 出力向けの追加キー。従来形式の出力には影響しない。
            "url": raw.get("html_url") or "",
            "updated_date": raw.get("updated_at") or "",
            "merged_date": raw.get("merged_at") or "",
            "labels": self._extract_labels(raw.get("labels")),
            "repository": self._repo,
            "provider": self._provider_name,
        }

    @staticmethod
    def _extract_labels(raw_labels: Any) -> list[str]:
        """labels 配列からラベル名の一覧を取り出す。"""
        labels: list[str] = []
        if isinstance(raw_labels, list):
            for label in raw_labels:
                if isinstance(label, dict):
                    name = label.get("name") or ""
                else:
                    name = str(label or "")
                if name:
                    labels.append(name)
        return labels

    def _extract_comment(self, raw: dict[str, Any]) -> dict[str, Any]:
        """コメントレスポンスから正規化された辞書を生成する。

        Args:
            raw: GitHub API のコメントレスポンス辞書

        Returns:
            正規化されたコメント情報辞書
        """
        user = raw.get("user") or {}
        return {
            "author": user.get("login", ""),
            "text": raw.get("body") or "",
            "created_date": raw["created_at"],
        }

    def _extract_review_comment(self, raw: dict[str, Any]) -> dict[str, Any]:
        """レビューコメントレスポンスから正規化された辞書を生成する。

        Args:
            raw: GitHub API のレビューコメントレスポンス辞書

        Returns:
            正規化されたレビューコメント情報辞書
        """
        user = raw.get("user") or {}
        line = raw.get("line") or raw.get("original_line") or 0
        return {
            "author": user.get("login", ""),
            "text": raw.get("body") or "",
            "file_path": raw["path"],
            "line": line,
            "created_date": raw["created_at"],
        }
