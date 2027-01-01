"""Bitbucket Data Center プロバイダ。REST API v1 を使用してPR情報を取得する。"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from pr2m_export.http_client import HttpClient
from pr2m_export.providers.base import BaseProvider


class BitbucketDCProvider(BaseProvider):
    """Bitbucket Data Center 用プロバイダ。

    Bitbucket DC REST API v1 を使用してPR情報を取得する。
    ページネーション、ステータスフィルタ、PR ID 指定に対応する。
    """

    # OKF の x-pr2m-provider 等に使うプロバイダ識別名
    _provider_name = "bitbucket_dc"

    def __init__(
        self,
        http_client: HttpClient,
        base_url: str,
        repo: str,
        state: str = "MERGED",
        pr_ids: Optional[list[int]] = None,
    ) -> None:
        """Bitbucket DCプロバイダを初期化する。

        Args:
            http_client: HTTP通信クライアント
            base_url: Bitbucket DC ベースURL（例: https://bitbucket.example.com/rest/api/1.0）
            repo: リポジトリパス（projects/{key}/repos/{slug} または {key}/{slug} 形式）
            state: 取得対象PRステータス（デフォルト: MERGED）
            pr_ids: 取得対象PR番号リスト（省略時は全PR）
        """
        self._http_client = http_client
        self._base_url = base_url.rstrip("/")
        self._repo_path = self._normalize_repo_path(repo)
        self._state = state
        self._pr_ids = pr_ids

    def list_pull_requests(self) -> list[dict[str, Any]]:
        """PR一覧を取得する。ページネーションを自動処理する。

        pr_ids が指定されている場合は個別APIで取得する。
        未指定の場合は一覧APIからページネーションで全件取得する。

        Returns:
            PR情報の辞書リスト
        """
        if self._pr_ids:
            # 指定IDのPRを個別に取得
            results: list[dict[str, Any]] = []
            for pr_id in self._pr_ids:
                detail = self.get_pull_request_detail(pr_id)
                results.append(detail)
            return results

        # 一覧APIからページネーションで全件取得
        url = f"{self._base_url}/{self._repo_path}/pull-requests"
        params = {"state": self._state}
        raw_prs = self._paginate(url, params)
        return [self._extract_pr_info(pr) for pr in raw_prs]

    def get_pull_request_detail(self, pr_id: int) -> dict[str, Any]:
        """特定PRの詳細情報を取得する。

        Args:
            pr_id: PR番号

        Returns:
            タイトル、説明、ステータス、作成者を含む辞書
        """
        url = f"{self._base_url}/{self._repo_path}/pull-requests/{pr_id}"
        raw = self._http_client.get(url)
        return self._extract_pr_info(raw)

    def get_comments(self, pr_id: int) -> list[dict[str, Any]]:
        """特定PRのコメント一覧を取得する。

        activities エンドポイントから COMMENT アクティビティをフィルタリングし、
        インラインコメント（ファイル行指定）を除外した通常コメントを返す。

        Args:
            pr_id: PR番号

        Returns:
            コメント情報の辞書リスト
        """
        url = f"{self._base_url}/{self._repo_path}/pull-requests/{pr_id}/activities"
        activities = self._paginate(url)
        comments: list[dict[str, Any]] = []

        for activity in activities:
            if activity.get("action") != "COMMENTED":
                continue
            comment = activity.get("comment", {})
            # インラインコメント（commentAnchor あり）はレビューコメントとして扱う
            if "commentAnchor" in activity:
                continue
            comments.append(self._extract_comment(comment))

        return comments

    def get_review_comments(self, pr_id: int) -> list[dict[str, Any]]:
        """特定PRのレビューコメント一覧を取得する。

        activities エンドポイントからインラインコメント（commentAnchor 付き）を抽出する。

        Args:
            pr_id: PR番号

        Returns:
            レビューコメント情報の辞書リスト
        """
        url = f"{self._base_url}/{self._repo_path}/pull-requests/{pr_id}/activities"
        activities = self._paginate(url)
        review_comments: list[dict[str, Any]] = []

        for activity in activities:
            if activity.get("action") != "COMMENTED":
                continue
            if "commentAnchor" not in activity:
                continue
            comment = activity.get("comment", {})
            anchor = activity["commentAnchor"]
            review_comments.append(
                {
                    "author": comment.get("author", {}).get("displayName", ""),
                    "text": comment.get("text", ""),
                    "file_path": anchor.get("path", ""),
                    "line": anchor.get("line", 0),
                    "created_date": self._format_timestamp(comment.get("createdDate", 0)),
                }
            )

        return review_comments

    def get_diff(self, pr_id: int) -> str:
        """特定PRの差分情報を取得する。

        diff エンドポイントから差分テキストを取得する。

        Args:
            pr_id: PR番号

        Returns:
            差分情報の文字列
        """
        url = f"{self._base_url}/{self._repo_path}/pull-requests/{pr_id}/diff"
        return self._http_client.get_text(url)

    def _paginate(self, url: str, params: Optional[dict] = None) -> list[dict[str, Any]]:
        """ページネーションを処理して全データを取得する。

        isLastPage フィールドで終端判定、start パラメータで次ページを要求する。

        Args:
            url: APIエンドポイントURL
            params: 追加クエリパラメータ

        Returns:
            全ページのデータを結合したリスト
        """
        all_values: list[dict[str, Any]] = []
        request_params = dict(params) if params else {}

        while True:
            response = self._http_client.get(url, params=request_params)
            values = response.get("values", [])
            all_values.extend(values)

            if response.get("isLastPage", True):
                break

            next_start = response.get("nextPageStart")
            if next_start is None:
                break
            request_params["start"] = next_start

        return all_values

    def _normalize_repo_path(self, repo: str) -> str:
        """リポジトリパスを正規化する。

        短縮形式 '{projectKey}/{repoSlug}' を
        'projects/{projectKey}/repos/{repoSlug}' に変換する。
        既に正規形式の場合はそのまま返す。

        Args:
            repo: リポジトリパス

        Returns:
            正規化されたリポジトリパス
        """
        repo = repo.strip("/")
        # 既に projects/xxx/repos/xxx 形式の場合はそのまま返す
        if repo.startswith("projects/") and "/repos/" in repo:
            return repo
        # 短縮形式: PROJ/repo → projects/PROJ/repos/repo
        parts = repo.split("/")
        if len(parts) == 2:
            return f"projects/{parts[0]}/repos/{parts[1]}"
        # その他の形式はそのまま返す
        return repo

    def _extract_pr_info(self, raw: dict[str, Any]) -> dict[str, Any]:
        """APIレスポンスからPR情報を抽出する。

        Args:
            raw: Bitbucket DC APIのPRレスポンス

        Returns:
            正規化されたPR情報辞書
        """
        author = (raw.get("author") or {}).get("user") or {}
        state = raw.get("state", "")
        return {
            "id": raw.get("id", 0),
            "title": raw.get("title", ""),
            "description": raw.get("description") or "",
            "state": state,
            "author": author.get("displayName", ""),
            "created_date": self._format_timestamp(raw.get("createdDate", 0)),
            # 以下は OKF 出力向けの追加キー。従来形式の出力には影響しない。
            # Bitbucket DC にはラベル相当の項目が無いため、応答に含まれる場合のみ拾う。
            "url": self._extract_url(raw.get("links")),
            "updated_date": self._format_timestamp(raw.get("updatedDate", 0)),
            # closedDate はマージ時・却下時の両方で入るため、MERGED の場合のみマージ日時とする
            "merged_date": (self._format_timestamp(raw.get("closedDate", 0)) if str(state).upper() == "MERGED" else ""),
            "labels": self._extract_labels(raw.get("labels")),
            "repository": self._repo_path,
            "provider": self._provider_name,
        }

    @staticmethod
    def _extract_url(links: Any) -> str:
        """links からPRのWeb URLを取り出す。

        Bitbucket DC は links.self[0].href、Bitbucket Cloud 形式は
        links.html.href に入るため、両方に対応する。取れない場合は空文字列。
        """
        if not isinstance(links, dict):
            return ""
        for key in ("html", "self"):
            value = links.get(key)
            if isinstance(value, dict) and value.get("href"):
                return str(value["href"])
            if isinstance(value, list):
                for item in value:
                    if isinstance(item, dict) and item.get("href"):
                        return str(item["href"])
        return ""

    @staticmethod
    def _extract_labels(raw_labels: Any) -> list[str]:
        """labels 配列からラベル名の一覧を取り出す（応答に含まれる場合のみ）。"""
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

    def _extract_comment(self, comment: dict[str, Any]) -> dict[str, Any]:
        """コメントデータを正規化する。

        Args:
            comment: Bitbucket DC APIのコメントレスポンス

        Returns:
            正規化されたコメント情報辞書
        """
        return {
            "author": comment.get("author", {}).get("displayName", ""),
            "text": comment.get("text", ""),
            "created_date": self._format_timestamp(comment.get("createdDate", 0)),
        }

    @staticmethod
    def _format_timestamp(timestamp_ms: int) -> str:
        """ミリ秒タイムスタンプをISO 8601形式に変換する。

        Args:
            timestamp_ms: ミリ秒単位のUNIXタイムスタンプ

        Returns:
            ISO 8601形式の日時文字列
        """
        if not timestamp_ms:
            return ""
        dt = datetime.fromtimestamp(timestamp_ms / 1000, tz=timezone.utc)
        return dt.isoformat()
